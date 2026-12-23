package org.opencontroller.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.SharedPreferences;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import android.widget.NumberPicker;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.TextView;
import java.util.function.IntConsumer;

import static org.opencontroller.android.DeckView.*;
import static org.opencontroller.android.Layout.*;

public final class ControllerActivity extends Activity {
    private LinearLayout header;
    private DeckView surface;
    private SharedPreferences prefs;
    private Deck.Settings settings;
    private TextView status;
    private ControllerBridge bridge;
    private String code, connection="Waiting";
    private int generation;
    private boolean foreground, paused, hidden;
    private static final String[] LEVELS={"Low","Normal","High"};

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        prefs=getSharedPreferences("controller",MODE_PRIVATE);
        getWindow().setDecorFitsSystemWindows(false);
        getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        LinearLayout panel=column();
        panel.setBackgroundColor(BG);
        panel.setOnApplyWindowInsetsListener((view,insets)->{
            android.graphics.Insets safe=insets.getInsets(WindowInsets.Type.displayCutout() | WindowInsets.Type.systemBars());
            view.setPadding(safe.left+dp(8),safe.top+dp(4),safe.right+dp(8),safe.bottom+dp(8));
            return insets;
        });
        header=row();
        panel.addView(header,new LinearLayout.LayoutParams(-1,-2));
        surface=new DeckView(this);
        panel.addView(surface,new LinearLayout.LayoutParams(-1,0,1));
        setContentView(panel);
        hideSystemBars();
        Layout initial=FOUR;
        try { initial=Layout.valueOf(prefs.getString("layout",FOUR.name())); }
        catch (IllegalArgumentException ignored) { }
        select(initial);
    }

    private void hideSystemBars() {
        WindowInsetsController bars=getWindow().getInsetsController();
        if (bars!=null) {
            bars.hide(WindowInsets.Type.systemBars());
            bars.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
        }
    }

    @Override protected void onResume() {
        super.onResume();
        foreground=true;
        if (!paused) startBridge();
        renderHeader();
    }

    @Override protected void onPause() {
        foreground=false;
        closeBridge();
        code=null;
        super.onPause();
    }

    @Override public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (focused) hideSystemBars();
        else if (surface!=null) surface.clear();
    }

    private void closeBridge() {
        ++generation;
        surface.connect(null);
        surface.clear();
        if (bridge!=null) bridge.stop();
        bridge=null;
        connection="Paused";
    }

    private void startBridge() {
        if (!foreground || paused) return;
        final int active=++generation;
        ControllerBridge.Status listener=(message,session)->runOnUiThread(()->{
            if (active!=generation) return;
            surface.connect(session);
            connection=session!=null?"Connected":message.endsWith("unavailable")?"Retry":"Waiting";
            if (status!=null) status.setText(connection);
        });
        Mode mode=settings.mode();
        bridge=code==null?new ControllerBridge(ControllerBridge.PORT,mode,listener)
                :new ControllerBridge(ControllerBridge.PORT,mode,code,listener);
        code=bridge.code();
        connection="Waiting";
        bridge.start();
    }

    private void select(Layout layout) {
        surface.clear();
        String k=layout.name()+".";
        Deck.Settings next=new Deck.Settings(layout);
        next.keys=layout.validate(prefs.getString(k+"keys",layout.defaults));
        next.alt=layout.alternate() && prefs.getBoolean(k+"alt",false);
        next.slide=layout.slide() && prefs.getBoolean(k+"slide",false);
        next.right=prefs.getBoolean(k+"right",false);
        next.haptics=prefs.getInt(k+"tap",0);
        next.sensitivity=prefs.getInt(k+"sensitivity",1);
        next.laser=prefs.getString(k+(next.alt?"analogLaser":"laser"),"Swipe");
        next.drums=prefs.getBoolean(k+"drums",false);
        next.rows=prefs.getInt(k+"rows",4);
        next.columns=prefs.getInt(k+"columns",4);
        next.base=prefs.getInt(k+"base",36);
        next.octave=prefs.getInt(k+"octave",5);
        next.gyro=surface.hasGyro() && prefs.getBoolean(k+"gyro",false);
        next.gyroGain=prefs.getInt(k+"gain",1);
        next.hover=prefs.getBoolean(k+"hover",false);
        next.width=prefs.getInt(k+"width",100);
        next.height=prefs.getInt(k+"height",100);
        next.left=prefs.getInt(k+"left",50);
        next.top=prefs.getInt(k+"top",50);
        boolean reconnect=settings!=null && settings.mode()!=next.mode();
        if (reconnect) closeBridge();
        settings=next;
        prefs.edit().putString("layout",layout.name()).apply();
        surface.configure(settings);
        if (reconnect) startBridge();
        renderHeader();
    }

    private void save() {
        Deck.Settings s=settings;
        String k=s.layout.name()+".";
        prefs.edit().putString(k+"keys",s.keys).putBoolean(k+"alt",s.alt)
            .putBoolean(k+"slide",s.slide).putBoolean(k+"right",s.right)
            .putInt(k+"tap",s.haptics).putInt(k+"sensitivity",s.sensitivity)
            .putString(k+(s.alt?"analogLaser":"laser"),s.laser)
            .putBoolean(k+"drums",s.drums).putInt(k+"rows",s.rows).putInt(k+"columns",s.columns)
            .putInt(k+"base",s.base).putInt(k+"octave",s.octave)
            .putBoolean(k+"gyro",s.gyro).putInt(k+"gain",s.gyroGain).putBoolean(k+"hover",s.hover)
            .putInt(k+"width",s.width).putInt(k+"height",s.height)
            .putInt(k+"left",s.left).putInt(k+"top",s.top).apply();
        select(s.layout);
    }

    private int dp(int size) { return Math.round(getResources().getDisplayMetrics().density*size); }
    private LinearLayout column() {
        LinearLayout box=new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        return box;
    }
    private LinearLayout row() {
        LinearLayout box=new LinearLayout(this);
        box.setGravity(Gravity.CENTER_VERTICAL);
        return box;
    }

    private TextView label(String text) {
        TextView v=new TextView(this);
        v.setText(text);
        v.setTextSize(14);
        v.setGravity(Gravity.CENTER);
        v.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        v.setTextColor(WHITE);
        v.setPadding(dp(12),dp(5),dp(12),dp(5));
        return v;
    }

    private TextView button(LinearLayout parent,String text,boolean active,Runnable action) {
        TextView v=label(text);
        v.setSingleLine();
        v.setMinWidth(dp(44));
        v.setMinHeight(dp(44));
        v.setTextColor(active?MINT:WHITE);
        GradientDrawable bg=new GradientDrawable();
        bg.setColor(active?0xff173831:PANEL);
        bg.setCornerRadius(dp(12));
        v.setBackground(new android.graphics.drawable.RippleDrawable(
            android.content.res.ColorStateList.valueOf(0x44ffffff),bg,null));
        v.setOnClickListener(view->{ surface.clear(); action.run(); });
        v.setFocusable(true);
        LinearLayout.LayoutParams params=new LinearLayout.LayoutParams(parent.getOrientation()==LinearLayout.VERTICAL?-1:-2,-2);
        params.setMargins(dp(3),dp(3),dp(3),dp(3));
        parent.addView(v,params);
        return v;
    }

    private void renderHeader() {
        header.removeAllViews();
        status=null;
        if (hidden) {
            button(header,"Show controls",false,()->{hidden=false;renderHeader();});
            return;
        }
        Deck.Settings s=settings;
        button(header,s.layout.title+" ▾",true,this::layouts).setContentDescription("Choose layout");
        HorizontalScrollView scroll=new HorizontalScrollView(this);
        LinearLayout actions=row();
        scroll.addView(actions);
        header.addView(scroll,new LinearLayout.LayoutParams(0,-2,1));
        button(actions,"Settings",false,this::preferences);
        if (s.mode()==Mode.KEYBOARD) button(actions,"Edit keys",false,this::bindings);
        if (s.layout.slide()) button(actions,s.slide?"Slide on":"Slide off",s.slide,()->{s.slide=!s.slide;save();});
        if (s.layout==TABLET) button(actions,"Tablet Area",false,this::areaEditor);
        if (s.layout==MIDI) {
            button(actions,"Piano",!s.drums,()->{s.drums=false;save();});
            button(actions,"Drums",s.drums,()->{s.drums=true;save();});
            if (s.drums) {
                button(actions,s.rows+" × "+s.columns,false,this::drums);
                button(actions,"Note "+s.base,false,this::drums);
            } else {
                int max=surface.getWidth()>=dp(900)?8:9;
                button(actions,"− Oct",false,()->{s.octave=Math.max(0,Math.min(max,s.octave)-1);save();});
                button(actions,"+ Oct",false,()->{s.octave=Math.min(max,s.octave+1);save();});
            }
        }
        button(actions,"Hide",false,()->{hidden=true;renderHeader();});
        status=button(header,connection,false,this::connectionMenu);
        if (code!=null && !paused) {
            TextView pair=button(header,code,true,()->{
                getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("Pairing code",code));
            });
            pair.setTypeface(Typeface.MONOSPACE,Typeface.BOLD);
            pair.setContentDescription("Copy pairing code");
        }
    }

    private void connectionMenu() {
        boolean retry=paused || connection.equals("Retry");
        new AlertDialog.Builder(this).setTitle("USB connection")
            .setMessage("Connect by USB and keep this app open. On the computer, forward port 47823 with ADB and select Use existing USB helper. Enter the pairing code in the desktop client.")
            .setNegativeButton("Close",null)
            .setPositiveButton(retry?"Connect":"Disconnect",(d,i)->{
                closeBridge(); paused=!retry;
                if (retry) { code=null; startBridge(); }
                renderHeader();
            }).show();
    }

    private AlertDialog dialog(String title,View content) {
        ScrollView scroll=new ScrollView(this);
        scroll.setPadding(dp(12),dp(8),dp(12),dp(8));
        scroll.addView(content);
        return new AlertDialog.Builder(this).setTitle(title).setView(scroll).setNegativeButton("Cancel",null).create();
    }

    private void layouts() {
        LinearLayout groups=row();
        groups.setGravity(Gravity.TOP);
        AlertDialog picker=dialog("Layout",groups);
        Layout[][] items={{FOUR,SEVEN,TAIKO},{IIDX,SDVX,AIR,ORBIT},{GAMEPAD,TRACKPAD,TABLET,MIDI}};
        String[] titles={"Rhythm","Arcade","Devices"};
        for (int i=0;i<items.length;i++) {
            LinearLayout col=column();
            groups.addView(col,new LinearLayout.LayoutParams(0,-2,1));
            TextView heading=label(titles[i]);
            heading.setTextColor(MUTED);
            col.addView(heading);
            for (Layout l:items[i]) button(col,l.title,settings.layout==l,()->{picker.dismiss();select(l);});
        }
        picker.show();
    }

    private void choice(String title,String[] options,int selected,IntConsumer action) {
        new AlertDialog.Builder(this).setTitle(title).setSingleChoiceItems(options,selected,(d,i)->{
            d.dismiss(); action.accept(i);
        }).setNegativeButton("Cancel",null).show();
    }

    private void preferences() {
        Deck.Settings s=settings;
        LinearLayout list=column();
        AlertDialog dialog=dialog(s.layout.title,list);
        if (s.layout.alternate()) {
            String alt=s.layout==AIR?"Slider I/O":"Controller";
            button(list,"Output · "+(s.alt?alt:"Keyboard"),s.alt,()->{
                dialog.dismiss();
                choice("Output",new String[]{"Keyboard",alt},s.alt?1:0,i->{
                    // Leave the old mode intact until select() releases its held controls.
                    prefs.edit().putBoolean(s.layout.name()+".alt",i==1).apply();
                    select(s.layout);
                });
            });
        }
        if (s.layout==IIDX) button(list,"Turntable · "+(s.right?"Right":"Left"),false,()->{
            dialog.dismiss(); s.right=!s.right; save();
        });
        if (s.layout==SDVX) {
            button(list,"Laser mode · "+s.laser,false,()->{
                dialog.dismiss();
                String[] modes={"Swipe",s.alt?"Turn":"Lever"};
                choice("Laser mode",modes,s.laser.equals("Swipe")?0:1,i->{s.laser=modes[i];save();});
            });
            button(list,"Laser sensitivity · "+LEVELS[s.sensitivity],false,()->{
                dialog.dismiss(); choice("Laser sensitivity",LEVELS,s.sensitivity,i->{s.sensitivity=i;save();});
            });
        }
        if (s.layout==TRACKPAD) {
            TextView gyro=button(list,surface.hasGyro()?"Gyro Aim · "+(s.gyro?LEVELS[s.gyroGain]:"Off"):"Gyroscope unavailable",s.gyro,()->{
                dialog.dismiss(); choice("Gyro Aim",new String[]{"Off","Low","Normal","High"},
                    s.gyro?s.gyroGain+1:0,i->{s.gyro=i>0;s.gyroGain=Math.max(0,i-1);save();});
            });
            gyro.setEnabled(surface.hasGyro());
        }
        if (s.layout==TABLET) button(list,"Stylus hover · "+(s.hover?"On":"Off"),s.hover,()->{
            dialog.dismiss();s.hover=!s.hover;save();
        });
        String[] taps={"Off","Light","Medium","Firm"};
        button(list,"Tap haptics · "+taps[s.haptics],false,()->{
            dialog.dismiss();choice("Tap haptics",taps,s.haptics,i->{s.haptics=i;save();});
        });
        dialog.show();
    }

    private void bindings() {
        Deck.Settings s=settings;
        LinearLayout fields=column();
        AlertDialog editor=dialog(s.layout.title+" bindings",fields);
        String[] keys={s.keys};
        String[] labels=new String[CHOICES.length()];
        for (int i=0;i<labels.length;i++) labels[i]=Layout.label(CHOICES.charAt(i));
        TextView[] rows=new TextView[keys[0].length()];
        Runnable refresh=()->{
            for (int i=0;i<rows.length;i++) rows[i].setText(s.layout.control(i)+"    ·    "+Layout.label(keys[0].charAt(i)));
        };
        for (int i=0;i<rows.length;i++) {
            int lane=i;
            rows[i]=button(fields,"",false,()->choice(s.layout.control(lane),labels,CHOICES.indexOf(keys[0].charAt(lane)),n->{
                keys[0]=assign(keys[0],lane,CHOICES.charAt(n)); refresh.run();
            }));
        }
        refresh.run();
        button(fields,"Restore defaults",true,()->{keys[0]=s.layout.defaults; refresh.run();});
        editor.setButton(AlertDialog.BUTTON_POSITIVE,"Save",(d,i)->{s.keys=keys[0];save();});
        editor.show();
    }

    private NumberPicker number(LinearLayout group,String name,int value,int min,int max) {
        LinearLayout slot=column();
        slot.addView(label(name));
        NumberPicker picker=new NumberPicker(this);
        picker.setMinValue(min);picker.setMaxValue(max);picker.setValue(value);
        picker.setWrapSelectorWheel(false);
        slot.addView(picker);
        slot.setGravity(Gravity.CENTER_HORIZONTAL);
        group.addView(slot,new LinearLayout.LayoutParams(0,-2,1));
        return picker;
    }

    private void drums() {
        Deck.Settings s=settings;
        LinearLayout group=row();
        NumberPicker rows=number(group,"Rows",s.rows,1,8), columns=number(group,"Columns",s.columns,1,8);
        NumberPicker base=number(group,"First note",s.base,0,128-s.rows*s.columns);
        NumberPicker.OnValueChangeListener resize=(v,old,next)->base.setMaxValue(128-rows.getValue()*columns.getValue());
        rows.setOnValueChangedListener(resize);
        columns.setOnValueChangedListener(resize);
        AlertDialog dialog=dialog("Drum grid",group);
        dialog.setButton(AlertDialog.BUTTON_POSITIVE,"Apply",(d,i)->{
            group.clearFocus();
            s.rows=rows.getValue();s.columns=columns.getValue();
            s.base=Math.min(base.getValue(),128-s.rows*s.columns);save();
        });
        dialog.show();
    }

    private void areaEditor() {
        Deck.Settings s=settings;
        LinearLayout fields=column();
        int[] values={s.width,s.height,s.left,s.top};
        String[] titles={"Width","Height","Horizontal position","Vertical position"};
        SeekBar[] controls=new SeekBar[4];
        View preview=new View(this) {
            final android.graphics.Paint paint=new android.graphics.Paint();
            @Override protected void onDraw(android.graphics.Canvas canvas) {
                float w=getWidth()*values[0]/100f,h=getHeight()*values[1]/100f;
                float x=(getWidth()-w)*values[2]/100f,y=(getHeight()-h)*values[3]/100f;
                paint.setColor(MINT);
                canvas.drawRect(x,y,x+w,y+h,paint);
            }
        };
        preview.setBackgroundColor(PANEL);
        fields.addView(preview,new LinearLayout.LayoutParams(-1,dp(66)));
        for(int i=0;i<4;i++) {
            int slot=i;
            TextView title=label(titles[i]+"   "+values[i]+"%");
            fields.addView(title);
            SeekBar bar=new SeekBar(this);
            controls[i]=bar;
            bar.setMin(i<2?15:0);bar.setMax(100);bar.setProgress(values[i]);
            bar.setContentDescription(titles[i]);
            bar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){
                public void onStartTrackingTouch(SeekBar bar) {}
                public void onStopTrackingTouch(SeekBar bar) {}
                public void onProgressChanged(SeekBar bar,int progress,boolean user) {
                    values[slot]=progress;
                    title.setText(titles[slot]+"   "+progress+"%");
                    preview.invalidate();
                }
            });
            fields.addView(bar);
        }
        button(fields,"Reset",false,()->{ for(int i=0;i<4;i++) controls[i].setProgress(i<2?100:50); });
        AlertDialog dialog=dialog("Tablet Area",fields);
        dialog.setButton(AlertDialog.BUTTON_POSITIVE,"Apply",(d,i)->{
            s.width=values[0];s.height=values[1];s.left=values[2];s.top=values[3];save();
        });
        dialog.show();
    }
}
