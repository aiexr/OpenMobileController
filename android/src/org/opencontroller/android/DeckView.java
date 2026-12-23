package org.opencontroller.android;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.view.HapticFeedbackConstants;
import android.view.MotionEvent;
import android.view.Surface;
import android.view.View;
import static org.opencontroller.android.Geometry.*;
import static org.opencontroller.android.Layout.*;

final class DeckView extends View implements Deck.Output, SensorEventListener {
    static final int BG=0xff0e1116, PANEL=0xff232933, WHITE=0xfff1f5fa, MUTED=0xffaab4c5,
            MINT=0xff61e5c3, CYAN=0xff6bccff, PINK=0xffff78a3, GOLD=0xffffb659;
    private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
    private final float density;
    private final SensorManager sensors;
    private final Sensor gyro;
    private boolean tracking, ticking;
    private long previous;
    private double rx, ry;
    private ControllerBridge.Session session;
    private Deck.Settings settings;
    Deck deck;

    DeckView(Context context) {
        super(context);
        density=getResources().getDisplayMetrics().density;
        paint.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        paint.setTextAlign(Paint.Align.CENTER);
        setBackgroundColor(BG);
        sensors=context.getSystemService(SensorManager.class);
        gyro=sensors==null ? null : sensors.getDefaultSensor(Sensor.TYPE_GYROSCOPE);
    }

    boolean hasGyro() { return gyro!=null; }

    void configure(Deck.Settings next) {
        clear();
        settings=next;
        setContentDescription(next.layout.title+" touch controls");
        if (getWidth()>0 && getHeight()>0) deck=new Deck(next,getWidth()/density,getHeight()/density,this);
        invalidate();
    }

    void connect(ControllerBridge.Session next) {
        if (session==next) return;
        clear();
        session=next;
    }

    @Override protected void onSizeChanged(int w,int h,int oldW,int oldH) {
        if (settings!=null && w>0 && h>0) configure(settings);
    }

    void clear() {
        if (deck!=null) deck.reset();
        removeCallbacks(pulse);
        ticking=false;
        updateGyro();
        invalidate();
    }

    @Override public void frame(Mode mode,String frame) {
        if (session!=null) session.send(mode,frame);
    }

    @Override public void tap() {
        if (settings.haptics==0) return;
        performHapticFeedback(settings.haptics==1 ? HapticFeedbackConstants.CLOCK_TICK :
                settings.haptics==2 ? HapticFeedbackConstants.KEYBOARD_TAP : HapticFeedbackConstants.CONFIRM);
    }

    private final Runnable pulse=new Runnable() {
        public void run() {
            ticking=deck!=null && deck.tick();
            if (ticking) postDelayed(this,12);
        }
    };

    @Override public boolean onTouchEvent(MotionEvent event) {
        if (deck==null) return false;
        int i=event.getActionIndex(), id=event.getPointerId(i);
        float x=event.getX(i)/density,y=event.getY(i)/density;
        switch (event.getActionMasked()) {
            case MotionEvent.ACTION_DOWN: case MotionEvent.ACTION_POINTER_DOWN:
                deck.down(id,x,y,event.getEventTime());
                break;
            case MotionEvent.ACTION_MOVE:
                for (int sample=0;sample<event.getHistorySize();sample++) {
                    for (int n=0;n<event.getPointerCount();n++) {
                        deck.move(event.getPointerId(n),event.getHistoricalX(n,sample)/density,
                                  event.getHistoricalY(n,sample)/density);
                    }
                }
                for (int n=0;n<event.getPointerCount();n++) {
                    deck.move(event.getPointerId(n),event.getX(n)/density,event.getY(n)/density);
                }
                deck.moved();
                break;
            case MotionEvent.ACTION_UP: case MotionEvent.ACTION_POINTER_UP:
                if ((event.getFlags() & MotionEvent.FLAG_CANCELED)!=0) { clear(); return true; }
                deck.move(id,x,y);
                deck.up(id,event.getEventTime());
                break;
            case MotionEvent.ACTION_CANCEL: clear(); return true;
            default: return false;
        }
        if (!ticking && !settings.alt && (settings.layout==IIDX || settings.layout==SDVX)) {
            ticking=true;
            postDelayed(pulse,12);
        }
        updateGyro();
        invalidate();
        return true;
    }

    @Override public boolean onHoverEvent(MotionEvent event) {
        if (deck!=null && settings.layout==TABLET && settings.hover &&
                event.getToolType(0)==MotionEvent.TOOL_TYPE_STYLUS && event.getActionMasked()!=MotionEvent.ACTION_HOVER_EXIT) {
            deck.hover(event.getX()/density,event.getY()/density);
            return true;
        }
        return super.onHoverEvent(event);
    }

    private void updateGyro() {
        boolean active=gyro!=null && session!=null && deck!=null && deck.aiming();
        if (active==tracking) return;
        previous=0;
        rx=ry=0;
        if (active) tracking=sensors.registerListener(this,gyro,SensorManager.SENSOR_DELAY_GAME);
        else { sensors.unregisterListener(this); tracking=false; }
    }

    @Override public void onAccuracyChanged(Sensor sensor,int accuracy) {}
    @Override public void onSensorChanged(SensorEvent event) {
        if (!tracking || !deck.aiming() || getDisplay()==null) return;
        double dt=(event.timestamp-previous)/1e9;
        previous=event.timestamp;
        if (dt<=0 || dt>.1) return;
        float x=event.values[0], y=event.values[1];
        switch (getDisplay().getRotation()) {
            case Surface.ROTATION_90: x=-event.values[1]; y=event.values[0]; break;
            case Surface.ROTATION_180: x=-x; y=-y; break;
            case Surface.ROTATION_270: x=event.values[1]; y=-event.values[0]; break;
            default: break;
        }
        double scale=dt*(settings.gyroGain==0?500:settings.gyroGain==1?950:1600);
        rx-=y*scale; ry-=x*scale;
        deck.relative(false,(int)rx,(int)ry);
        rx%=1; ry%=1;
    }

    private void fill(int color) {
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(color);
    }

    private void text(Canvas c,String label,float x,float y,float size,int color) {
        fill(color);
        paint.setTextSize(size);
        c.drawText(label,x,y-(paint.ascent()+paint.descent())/2,paint);
    }

    @Override protected void onDraw(Canvas c) {
        if (deck==null) return;
        c.save();
        c.scale(density,density);
        Geometry g=deck.g;
        switch (settings.layout) {
            case TAIKO:
                for (int i : new int[]{0,3}) {
                    float radius=g.radius;
                    int head=i==0?1:2;
                    for (int lane:new int[]{i,head}) {
                        float r=lane==i?radius:radius*.67f;
                        fill(deck.held(lane)?MINT:lane==i?0xff2d76a5:0xffba4547);
                        c.drawArc(g.w/2-r,g.h-r,g.w/2+r,g.h+r,i==0?180:270,90,true,paint);
                        float distance=lane==i?.58f:.28f;
                        text(c,label(settings.keys.charAt(lane)),g.w/2+(i==0?-1:1)*distance*radius,
                                g.h-distance*radius,Math.min(24,radius*.13f),deck.held(lane)?BG:WHITE);
                    }
                }
                fill(BG);
                c.drawRect(g.w/2-1,0,g.w/2+1,g.h,paint);
                break;
            case ORBIT:
                float cx=g.w/2,cy=g.h/2,r=g.area.w/2;
                for (int i=0;i<8;i++) {
                    fill(i%2==0?0xff224358:0xff1e3546);
                    c.drawArc(cx-r,cy-r,cx+r,cy+r,i*45-89,43,true,paint);
                    double a=Math.toRadians(i*45-67.5);
                    text(c,""+(i+1),cx+(float)Math.cos(a)*r*.84f,cy+(float)Math.sin(a)*r*.84f,r*.12f,MINT);
                }
                fill(PANEL); c.drawCircle(cx,cy,r*.64f,paint);
                fill(BG); c.drawCircle(cx,cy,r*.21f,paint);
                break;
            case AIR:
                float u=g.w/16;
                for (int i=0;i<16;i++) {
                    for (int j=0;j<2;j++) {
                        fill(deck.lit(i,j)?MINT:i%2==0?PANEL:0xff303b4c);
                        c.drawRoundRect(i*u+1,j*g.h/2+2,(i+1)*u-1,(j+1)*g.h/2-2,5,5,paint);
                    }
                    text(c,settings.alt?""+(i+1):label(settings.keys.charAt(i)),(i+.5f)*u,g.h*.81f,
                            Math.min(20,u*.48f),deck.lit(i,1)?BG:WHITE);
                }
                if (deck.isAir()) { fill(MINT); c.drawRect(0,0,g.w,6,paint); }
                break;
            case TABLET:
                Pad a=g.area;
                fill(0xff123a3b); c.drawRoundRect(a.x,a.y,a.x+a.w,a.y+a.h,9,9,paint);
                paint.setStyle(Paint.Style.STROKE); paint.setStrokeWidth(2); paint.setColor(MINT);
                c.drawRoundRect(a.x+1,a.y+1,a.x+a.w-1,a.y+a.h-1,9,9,paint);
                text(c,settings.width+"% × "+settings.height+"%",a.cx(),a.cy(),Math.min(16,a.w/8),MINT);
                break;
            case TRACKPAD:
                fill(PANEL); c.drawRoundRect(0,0,g.w,g.pads.get(0).y-4,12,12,paint);
                for (float x=15;x<g.w;x+=20) for(float y=12;y<g.pads.get(0).y-8;y+=20) {
                    fill(0xff3a4250); c.drawCircle(x,y,1,paint);
                }
                break;
            case SDVX:
                text(c,settings.laser,g.w/2,g.pads.get(0).cy(),16,MUTED);
                break;
            default: break;
        }
        for (Pad p:g.pads) drawPad(c,p);
        if (settings.layout==ORBIT || settings.layout==TABLET || settings.layout==TRACKPAD || settings.layout==AIR) {
            for (Deck.Finger f:deck.fingers.values()) if (f.pad==null) {
                fill(0x4061e5c3); c.drawCircle(f.x,f.y,24,paint);
                fill(MINT); c.drawCircle(f.x,f.y,7,paint);
            }
        }
        c.restore();
    }

    private void drawPad(Canvas c,Pad p) {
        if (p.round()) {
            boolean stick=p.kind==Kind.STICK;
            int color=p.index==0?CYAN:PINK;
            float r=p.w/2;
            fill(PANEL); c.drawCircle(p.cx(),p.cy(),r-2,paint);
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(2); paint.setColor(color);
            c.drawCircle(p.cx(),p.cy(),r-4,paint);
            if (stick) {
                float x=p.cx()+deck.sticks[p.index][0]*p.w*.33f/32767;
                float y=p.cy()+deck.sticks[p.index][1]*p.w*.33f/32767;
                fill(color); c.drawCircle(x,y,r*.33f,paint);
                text(c,p.label,x,y,r*.31f,BG);
            } else {
                float degrees=deck.sticks[0][p.index]*180f/32767;
                for (Deck.Finger f:deck.fingers.values()) if (f.pad==p && !settings.alt) {
                    degrees=(float)Math.toDegrees(Math.atan2(f.y-p.cy(),f.x-p.cx()))+90;
                }
                c.save(); c.rotate(degrees,p.cx(),p.cy());
                fill(color); c.drawRoundRect(p.cx()-2,p.y+3,p.cx()+2,p.y+r*.36f,2,2,paint);
                c.restore();
                text(c,p.label,p.cx(),p.cy(),Math.min(18,r*.31f),color);
            }
            return;
        }
        boolean on=p.kind==Kind.AIM?deck.aiming():deck.held(p.index);
        boolean ivory=p.kind==Kind.PIANO || (settings.layout==IIDX && p.kind==Kind.PAD);
        int color=on?MINT:ivory?WHITE:p.kind==Kind.FX?GOLD:p.kind==Kind.DARK || p.kind==Kind.SHARP?0xff151b25:PANEL;
        int ink=on || ivory || p.kind==Kind.FX?BG:WHITE;
        float gap=Math.min(2,Math.min(p.w,p.h)*.05f);
        float radius=p.kind==Kind.BUTTON && p.index<4?p.h/2:Math.min(10,p.h*.14f);
        fill(color);
        c.drawRoundRect(p.x+gap,p.y+gap,p.x+p.w-gap,p.y+p.h-gap,radius,radius,paint);
        float size=Math.min(Math.min(26,p.h*.42f),p.w/(.8f*p.label.length()+.7f));
        if (p.kind==Kind.BUTTON || p.kind==Kind.AIM || p.kind==Kind.CLICK) size=Math.min(size,16);
        text(c,p.label,p.cx(),p.y+p.h*(ivory?.83f:.5f),size,ink);
    }
}
