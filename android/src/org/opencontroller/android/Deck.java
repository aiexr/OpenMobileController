package org.opencontroller.android;

import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;
import static org.opencontroller.android.Layout.*;
import static org.opencontroller.android.Geometry.*;

/** All touch state lives on the UI thread. Only complete frames cross to the writer. */
final class Deck {
    static final class Settings {
        final Layout layout;
        String keys;
        boolean alt, slide, right, drums, gyro, hover;
        int rows=4, columns=4, base=36, octave=5;
        int width=100, height=100, left=50, top=50;
        int haptics, sensitivity=1, gyroGain=1;
        String laser="Swipe";

        Settings(Layout layout) {
            this.layout=layout;
            keys=layout.defaults;
        }

        Mode mode() { return layout.mode(alt); }
    }

    interface Output {
        void frame(Mode mode, String frame);
        void tap();
    }

    static final class Finger {
        final float startX, startY;
        float x,y,ground;
        boolean air;
        int lane=-1, slot=-1;
        final Pad pad;
        double angle, travel;
        Finger(float x,float y,Pad pad) {
            this.pad=pad;
            this.x=startX=x;
            this.y=startY=ground=y;
        }
    }

    final Settings s;
    final Geometry g;
    final Map<Integer,Finger> fingers = new LinkedHashMap<>();
    private final Output out;
    private final int[] owners = new int[128];
    private final Finger[] slots = new Finger[10];
    final int[][] sticks = new int[2][2];
    private final double[] turns = new double[2];
    private final Pulse[] pulses = {new Pulse(), new Pulse()};
    private int cells, beams;
    private int tapCount;
    private long tapStart;
    private boolean canTap;
    private float remX,remY;
    private int lastHoverX=-1, lastHoverY=-1;

    Deck(Settings settings,float w,float h,Output out) {
        s=settings;
        g=new Geometry(s,w,h);
        this.out=out;
    }

    boolean held(int index) { return owners[index] > 0; }
    boolean isAir() { return beams!=0; }
    boolean lit(int i, int row) { return (cells & (1 << (2*(15-i)+row)))!=0; }
    boolean aiming() { return hasKind(Kind.AIM); }

    private boolean hasKind(Kind kind) {
        for (Finger f:fingers.values()) if (f.pad!=null && f.pad.kind==kind) return true;
        return false;
    }

    private void send(String data) { out.frame(s.mode(),data); }
    private void edge(String name,boolean down) { send((down?"D ":"U ")+name+"\n"); }

    private void press(int lane,boolean down) {
        switch (s.mode()) {
            case GAMEPAD: send("B "+BUTTONS[lane]+(down?" 1\n":" 0\n")); break;
            case MIDI: edge((s.drums?"Drum":"Piano")+lane,down); break;
            case TRACKPAD: edge(lane==0?"MouseL":"MouseR",down); break;
            case KEYBOARD: edge(key(s.keys.charAt(lane)),down); break;
            default: throw new IllegalStateException("No button output in "+s.mode());
        }
        if (down) out.tap();
    }

    // Multiple contacts on the same key share its down/up pair.
    private void own(Finger f, int lane) {
        if (f.lane==lane) return;
        if (f.lane>=0 && --owners[f.lane]==0) press(f.lane,false);
        f.lane=lane;
        if (lane>=0 && owners[lane]++==0) press(lane,true);
    }

    void down(int id,float x,float y,long now) {
        if (fingers.containsKey(id)) return;
        Pad pad=g.hit(x,y);
        Finger f=new Finger(x,y,pad);
        if (pad!=null && pad.round()) {
            for (Finger other:fingers.values()) if (other.pad==pad) return;
        }
        if (s.layout==TABLET && (!g.area.hit(x,y) || !fingers.isEmpty())) return;
        if (s.layout==ORBIT) {
            if (Math.hypot(x-g.area.cx(),y-g.area.cy())>g.area.w/2) return;
            for (int i=0;i<slots.length;i++) if (slots[i]==null) {
                f.slot=i; slots[i]=f; break;
            }
            if (f.slot<0) return;
        }
        fingers.put(id,f);
        switch (s.layout) {
            case ORBIT: snapshot(); out.tap(); break;
            case AIR: updateAir(); break;
            case TABLET:
                lastHoverX=lastHoverY=-1;
                absolute(x,y);
                edge("MouseL",true);
                out.tap();
                break;
            case TRACKPAD:
                remX=remY=0;
                if (pad!=null) {
                    canTap=false;
                    if (pad.kind==Kind.CLICK) own(f,pad.index);
                } else {
                    int n=trackCount();
                    if (n==1) { canTap=true; tapStart=now; tapCount=0; }
                    if (++tapCount>2 || now-tapStart>120 || hasKind(Kind.CLICK) || aiming()) canTap=false;
                }
                break;
            case GAMEPAD:
                if (pad!=null && pad.kind==Kind.BUTTON) own(f,pad.index);
                break;
            default:
                if (pad!=null && pad.kind==Kind.DIAL) {
                    f.angle=angle(pad,x,y);
                    if (s.laser.equals("Lever") && s.layout==SDVX && !s.alt) lever(f);
                } else own(f,g.lane(x,y));
        }
    }

    void move(int id,float x,float y) {
        Finger f=fingers.get(id);
        if (f==null || (x==f.x && y==f.y)) return;
        float oldX=f.x, oldY=f.y;
        f.x=x; f.y=y;
        switch (s.layout) {
            case ORBIT:
                double dist=Math.hypot(x-g.area.cx(),y-g.area.cy());
                if (dist>g.area.w/2) {
                    f.x=g.area.cx()+(float)((x-g.area.cx())*g.area.w/(2*dist));
                    f.y=g.area.cy()+(float)((y-g.area.cy())*g.area.h/(2*dist));
                }
                break; // Send one complete snapshot after all fingers move.
            case TRACKPAD:
                if (f.pad==null) track(f,x-oldX,y-oldY);
                break;
            case TABLET: absolute(x,y); break;
            case GAMEPAD:
                if (f.pad!=null && f.pad.kind==Kind.STICK) {
                    double d=Math.max(f.pad.w*.33,Math.hypot(x-f.startX,y-f.startY));
                    stick(f.pad.index,(int)Math.round(32767*(x-f.startX)/d),(int)Math.round(32767*(y-f.startY)/d));
                }
                break;
            case MIDI:
                if (!s.drums) own(f,g.lane(x,y));
                break;
            default:
                if (f.pad!=null && f.pad.kind==Kind.DIAL) { dial(f,oldX); break; }
                if (s.layout!=AIR && !s.slide) break;
                // Include narrow lanes between coalesced samples.
                int steps=Math.min(256,1+(int)(Math.hypot(x-oldX,y-oldY)/Math.max(1,Math.min(g.w/48,g.h/24))));
                for (int i=1;i<=steps;i++) {
                    f.x=oldX+(x-oldX)*i/steps;
                    f.y=oldY+(y-oldY)*i/steps;
                    if (s.layout==AIR) {
                        f.ground=Math.max(f.ground,f.y);
                        float lift=Math.min(50,Math.max(22,g.h*.14f));
                        if (f.ground-f.y >= lift) f.air=true;
                        if (f.ground-f.y < lift*.55f) f.air=false;
                        updateAir();
                    } else own(f,g.lane(f.x,f.y));
                }
        }
    }

    void moved() { if (s.layout==ORBIT && !fingers.isEmpty()) snapshot(); }

    void up(int id,long now) {
        Finger f=fingers.remove(id);
        if (f==null) return;
        if (f.lane>=0) own(f,-1);
        if (f.pad!=null && f.pad.kind==Kind.STICK) stick(f.pad.index,0,0);
        if (f.pad!=null && f.pad.kind==Kind.DIAL) pulses[f.pad.index].stop();
        switch (s.layout) {
            case ORBIT: slots[f.slot]=null; snapshot(); break;
            case AIR: updateAir(); break;
            case TABLET: edge("MouseL",false); break;
            case TRACKPAD:
                remX=remY=0;
                if (f.pad==null && trackCount()==0 && canTap && now-tapStart<=260) {
                    press(tapCount-1,true);
                    press(tapCount-1,false);
                }
                break;
            default: break;
        }
    }

    void reset() {
        canTap=false;
        for (Integer id:fingers.keySet().toArray(new Integer[0])) up(id,0);
        if (s.mode()==Mode.GAMEPAD) {
            turns[0]=turns[1]=0;
            stick(0,0,0);
            stick(1,0,0);
        }
        lastHoverX=lastHoverY=-1;
    }

    private void updateAir() {
        int bits=0, air=0;
        for (Finger f:fingers.values()) {
            if (f.air) {
                int level=clamp((int)((f.ground-f.y)*12/g.h),1,6);
                air|=(1<<level)-1;
            } else if (f.x>=0 && f.x<g.w && f.y>=0 && f.y<g.h) {
                int lane=Math.min(15,(int)(f.x*16/g.w));
                bits|=1<<(2*(15-lane)+(f.y>=g.h/2?1:0));
            }
        }
        if (bits==cells && air==beams) return;
        if (s.alt) {
            send(String.format(Locale.ROOT,"S %08X %02X\n",bits,air));
            if ((bits & ~cells)!=0 || (beams==0 && air!=0)) out.tap();
        } else {
            for (int pass=0;pass<2;pass++) for (int i=0;i<=16;i++) {
                boolean next=i==16 ? air!=0 : (bits & (3<<(2*(15-i))))!=0;
                if (next==(pass==1) && held(i)!=next) {
                    owners[i]=pass;
                    press(i,next);
                }
            }
        }
        cells=bits; beams=air;
    }

    static int clamp(int value,int min,int max) { return Math.min(max, Math.max(min,value)); }
    private static int unit(float value,float origin,float size) {
        return clamp(Math.round((value-origin)*9999/size),0,9999);
    }

    private void snapshot() {
        StringBuilder frame=new StringBuilder();
        for (Finger f:slots) if (f!=null) {
            frame.append("T ").append(f.slot).append(' ').append(unit(f.x,g.area.x,g.area.w))
                 .append(' ').append(unit(f.y,g.area.y,g.area.h)).append('\n');
        }
        send(frame.append("F\n").toString());
    }

    void hover(float x,float y) {
        if (s.layout==TABLET && s.hover && fingers.isEmpty() && g.area.hit(x,y)) absolute(x,y);
    }

    private void absolute(float x,float y) {
        int ax=unit(x,g.area.x,g.area.w), ay=unit(y,g.area.y,g.area.h);
        if (ax!=lastHoverX || ay!=lastHoverY) send("A "+ax+" "+ay+"\n");
        lastHoverX=ax; lastHoverY=ay;
    }

    private int trackCount() {
        int n=0;
        for (Finger f:fingers.values()) if (f.pad==null) n++;
        return n;
    }

    private void track(Finger f,float dx,float dy) {
        int n=trackCount();
        if (n<1 || n>2) return;
        if (canTap) {
            if (Math.hypot(f.x-f.startX,f.y-f.startY)<5) return;
            canTap=false;
            dx=f.x-f.startX; dy=f.y-f.startY;
        }
        float gain=n==1 ? 1.35f : -1f/36;
        remX+=dx*gain; remY+=dy*gain;
        relative(n==2,(int)remX,(int)remY);
        remX%=1; remY%=1;
    }

    void relative(boolean scroll,int x,int y) {
        if (s.layout!=TRACKPAD || (x==0 && y==0)) return;
        int limit=scroll?120:2048;
        send((scroll?"S ":"M ")+clamp(x,-limit,limit)+" "+clamp(y,-limit,limit)+"\n");
    }

    private void stick(int side,int x,int y) {
        if (sticks[side][0]==x && sticks[side][1]==y) return;
        sticks[side][0]=x; sticks[side][1]=y;
        send((side==0?"J L ":"J R ")+x+" "+y+"\n");
    }

    private double angle(Pad dial,float x,float y) {
        return Math.hypot(x-dial.cx(),y-dial.cy()) < dial.w*.055 ? Double.NaN :
                Math.atan2(y-dial.cy(),x-dial.cx());
    }

    private void dial(Finger f,float oldX) {
        Pad p=f.pad;
        if (s.layout==SDVX && !s.alt && s.laser.equals("Lever")) { lever(f); return; }
        double delta;
        if (s.layout==SDVX && s.laser.equals("Swipe")) delta=(f.x-oldX)/p.w;
        else {
            double next=angle(p,f.x,f.y), previous=f.angle;
            f.angle=next;
            if (Double.isNaN(next) || Double.isNaN(previous)) return;
            delta=Math.IEEEremainder(next-previous,Math.PI*2)/(Math.PI*2);
        }
        if (s.layout==SDVX) delta*=s.sensitivity==0?.5:s.sensitivity==2?2:1;
        if (s.alt) {
            turns[p.index]+=delta;
            turns[p.index]-=Math.floor(turns[p.index]+.5);
            stick(0,(int)Math.round(turns[0]*65534),(int)Math.round(turns[1]*65534));
        } else {
            f.travel+=delta*24;
            int steps=(int)f.travel;
            f.travel-=steps;
            if (steps!=0) pulses[p.index].queue(p.index,steps,false);
        }
    }

    private void lever(Finger f) {
        float offset=(f.x-f.pad.cx())/f.pad.w;
        if (Math.abs(offset)<.09f) pulses[f.pad.index].stop();
        else pulses[f.pad.index].queue(f.pad.index,offset>0?1:-1,true);
    }

    boolean tick() { return pulses[0].tick() | pulses[1].tick(); }

    private final class Pulse {
        int lane=-1, remaining;
        boolean down, repeat;
        void queue(int dial,int steps,boolean continuous) {
            int next=(s.layout==IIDX?7:6)+dial*2+(steps>0?1:0);
            if (next!=lane) stop();
            lane=next;
            repeat=continuous;
            remaining=Math.min(4,remaining+Math.abs(steps));
            if (!down) tick();
        }
        boolean tick() {
            if (down) { press(lane,false); down=false; }
            else if (repeat || remaining>0) {
                press(lane,true); down=true;
                if (remaining>0) remaining--;
            }
            return down || repeat || remaining>0;
        }
        void stop() {
            if (down) press(lane,false);
            remaining=0; down=repeat=false; lane=-1;
        }
    }
}
