package org.opencontroller.android;

import java.util.ArrayList;
import java.util.List;

import static org.opencontroller.android.Layout.*;

// All dimensions are in dp. Hit testing and rendering share the same shapes.
final class Geometry {
    enum Kind { PAD, DARK, FX, PIANO, SHARP, DRUM, DIAL, BUTTON, STICK, CLICK, AIM }
    static final class Pad {
        final Kind kind;
        final int index;
        final String label;
        final float x,y,w,h;

        Pad(Kind kind, int index, String label, float x, float y, float w, float h) {
            this.kind = kind;
            this.index = index;
            this.label = label;
            this.x = x; this.y = y; this.w = w; this.h = h;
        }

        float cx() { return x + w/2; }
        float cy() { return y + h/2; }
        boolean round() { return kind == Kind.DIAL || kind == Kind.STICK; }
        boolean hit(float px, float py) {
            if (round()) return Math.hypot(px-cx(),py-cy()) <= w/2;
            return px >= x && py >= y && px < x+w && py < y+h;
        }
    }

    static final String[] BUTTONS = {"A","B","X","Y","LB","RB","LT","RT","BACK","START","UP","DOWN","LEFT","RIGHT"};
    private static final String[] NOTES = {"C","D","E","F","G","A","B"};
    private static final int[] OFFSETS = {0,2,4,5,7,9,11};
    final List<Pad> pads = new ArrayList<>();
    final float w,h;
    final Layout layout;
    final Pad area;
    final float radius;

    Geometry(Deck.Settings s, float width, float height) {
        w = width; h = height; layout = s.layout;
        radius = Math.min(w/2,h);
        float side = Math.min(w,h);
        if (layout == TABLET) {
            float aw = w*s.width/100, ah = h*s.height/100;
            area = new Pad(Kind.PAD,0,"",(w-aw)*s.left/100,(h-ah)*s.top/100,aw,ah);
        } else {
            area = new Pad(Kind.PAD,0,"",(w-side)/2,(h-side)/2,side,side);
        }

        switch (layout) {
            case FOUR: case SEVEN:
                float unit = w/s.keys.length();
                for (int i=0; i<s.keys.length(); ++i) key(s,Kind.PAD,i,i*unit,0,unit,h);
                break;
            case IIDX:
                float d = Math.min(h*.9f,w*.32f);
                float start = s.right ? 0 : d+10, u = (w-d-10)/4;
                for (int i=0; i<4; i++) key(s,Kind.PAD,2*i,start+i*u,h*.35f,u,h*.65f);
                for (int i=1; i<4; i++) key(s,Kind.DARK,i*2-1,start+(i-.41f)*u,0,.82f*u,h*.46f);
                pads.add(new Pad(Kind.DIAL,0,"Scratch",s.right ? w-d : 0,(h-d)/2,d,d));
                break;
            case SDVX:
                float size = Math.min(h*.35f,w*.24f);
                pads.add(new Pad(Kind.DIAL,0,"VOL-L",0,0,size,size));
                pads.add(new Pad(Kind.DIAL,1,"VOL-R",w-size,0,size,size));
                for (int i=0; i<4; i++) key(s,Kind.PAD,i,i*w/4,h*.36f,w/4,h*.39f);
                for (int i=0; i<2; i++) key(s,Kind.FX,i+4,i*w/2,h*.75f,w/2,h*.25f);
                break;
            case GAMEPAD:
                gamepad();
                break;
            case TRACKPAD:
                float bar = Math.min(54,h*.24f);
                float third = w/(s.gyro ? 3 : 2);
                pads.add(new Pad(Kind.CLICK,0,"Left",0,h-bar,third,bar));
                pads.add(new Pad(Kind.CLICK,1,"Right",w-third,h-bar,third,bar));
                if (s.gyro) pads.add(new Pad(Kind.AIM,0,"Hold to aim",third,h-bar,third,bar));
                break;
            case MIDI:
                if (s.drums) {
                    for (int i=0; i<s.rows*s.columns; i++) {
                        pads.add(new Pad(Kind.DRUM, s.base+i, String.valueOf(i+1),
                            (i%s.columns)*w/s.columns,(s.rows-1-i/s.columns)*h/s.rows,w/s.columns,h/s.rows));
                    }
                } else {
                    int count = w >= 900 ? 15 : 8;
                    float kw = w/count;
                    int base = 12*Math.min(s.octave, count == 15 ? 8 : 9);
                    for (int i=0; i<count; i++) {
                        int note = base+12*(i/7)+OFFSETS[i%7];
                        pads.add(new Pad(Kind.PIANO,note,NOTES[i%7]+(note/12),i*kw,0,kw,h));
                    }
                    for (int i=0; i<count-1; i++) {
                        if (i%7 == 2 || i%7 == 6) continue;
                        int note = pads.get(i).index+1;
                        pads.add(new Pad(Kind.SHARP,note,NOTES[i%7]+"♯",kw*(i+.7f),0,.6f*kw,.6f*h));
                    }
                }
                break;
            default: break;
        }
    }

    private void key(Deck.Settings s, Kind kind, int i, float x, float y, float width, float height) {
        String name = s.alt ? BUTTONS[i] : label(s.keys.charAt(i));
        pads.add(new Pad(kind,i,name,x,y,width,height));
    }

    private void gamepad() {
        float unit = Math.min(w/16,h/6.4f);
        float[][] positions = {{13.55f,4.15f},{14.65f,3.05f},{12.45f,3.05f},{13.55f,1.95f},
                {4,.75f},{12,.75f},{1.45f,.75f},{14.55f,.75f},{7.1f,2.1f},{8.9f,2.1f},
                {2.45f,1.95f},{2.45f,4.15f},{1.35f,3.05f},{3.55f,3.05f}};
        for (int i=0; i<positions.length; i++) {
            float width = unit*(i>=4 && i<=7 ? 2.3f : i==8 || i==9 ? 1.6f : 1.06f);
            pads.add(new Pad(Kind.BUTTON,i,BUTTONS[i],w/2+(positions[i][0]-8)*unit-width/2,
                    h/2+(positions[i][1]-3.2f)*unit-unit/2,width,unit));
        }
        for (int i=0;i<2;i++) pads.add(new Pad(Kind.STICK,i,i==0?"L":"R",
                w/2+(i==0?-3.95f:1.15f)*unit,h/2+.2f*unit,2.8f*unit,2.8f*unit));
    }

    Pad hit(float x, float y) {
        for (int i=pads.size()-1; i>=0; --i) if (pads.get(i).hit(x,y)) return pads.get(i);
        return null;
    }

    int lane(float x,float y) {
        if (layout == TAIKO) {
            double distance = Math.hypot(x-w/2,y-h);
            if (y>h || distance>radius) return -1;
            boolean rim = distance >= .67*radius;
            return x<w/2 ? (rim?0:1) : (rim?3:2);
        }
        Pad p = hit(x,y);
        return p==null || p.kind==Kind.DIAL ? -1 : p.index;
    }
}
