package org.opencontroller.android;

import java.util.*;
import static org.opencontroller.android.Layout.*;

final class DeckTest implements Deck.Output {
    private final StringBuilder events=new StringBuilder();
    private Deck deck;

    public void frame(Mode mode,String frame) {
        if (mode!=deck.s.mode()) throw new AssertionError("Wrong mode");
        events.append(frame);
    }
    public void tap() {}

    private Deck create(Layout layout, boolean alternate) {
        Deck.Settings settings=new Deck.Settings(layout);
        settings.alt=alternate;
        return use(settings);
    }
    private Deck use(Deck.Settings s) {
        events.setLength(0);
        return deck=new Deck(s,800,400,this);
    }
    private void expect(String value) {
        if (!events.toString().equals(value))
            throw new AssertionError(deck.s.layout+" expected "+value+" got "+events);
        events.setLength(0);
    }
    private void tap(float x,float y) { deck.down(9,x,y,10); deck.up(9,40); }
    static void run() {
        DeckTest t=new DeckTest();
        t.rhythm();
        t.arcade();
        t.pointers();
        t.instruments();
        System.out.println("Android layout, multitouch, mapping, pointer, controller and MIDI checks passed.");
    }

    private void rhythm() {
        for (Layout l:values()) {
            if (!l.defaults.equals(l.validate(l.defaults))) throw new AssertionError(l);
        }
        if (!"FDJK".equals(assign("DFJK",0,'F'))) throw new AssertionError();
        create(FOUR,false);
        deck.down(3,50,10,0);
        deck.down(7,155,30,0);
        deck.move(3,750,10);
        deck.up(7,10);
        expect("D KeyD\n");
        deck.reset();
        expect("U KeyD\n");
        deck.s.slide=true;
        deck.down(1,10,40,0);deck.move(1,790,40);deck.up(1,20);
        expect("D KeyD\nU KeyD\nD KeyF\nU KeyF\nD KeyJ\nU KeyJ\nD KeyK\nU KeyK\n");
        create(SEVEN,false);tap(400,200);expect("D Space\nU Space\n");
        create(TAIKO,false);tap(20,390);tap(460,320);tap(5,5);
        expect("D KeyD\nU KeyD\nD KeyJ\nU KeyJ\n");
        create(AIR,false);
        deck.down(3,10,330,0);
        deck.move(3,10,100);deck.move(3,10,330);deck.reset();
        expect("D KeyA\nU KeyA\nD Space\nU Space\nD KeyA\nU KeyA\n");
        create(AIR,true);
        deck.down(2,780,20,0);deck.down(4,5,350,0);deck.move(4,5,50);
        expect("S 00000001 00\nS 80000001 00\nS 00000001 01\nS 00000001 03\nS 00000001 07\nS 00000001 0F\nS 00000001 1F\nS 00000001 3F\n");
    }

    private void arcade() {
        create(IIDX,false);
        deck.down(1,225,200,0); deck.move(1,128,300); deck.tick(); deck.up(1,30);
        expect("D KeyE\nU KeyE\n");
        create(IIDX,true);
        deck.down(1,225,200,0); deck.move(1,128,300); deck.up(1,30);
        expect("J L 16384 0\n");
        deck.reset();expect("J L 0 0\n");
        create(SDVX,true);
        deck.down(1,70,70,0);deck.down(2,730,70,0);
        deck.move(1,105,70);deck.move(2,695,70);tap(80,180);deck.reset();
        expect("J L 16384 0\nJ L 16384 -16383\nB A 1\nB A 0\nJ L 0 0\n");
        create(SDVX,false);
        deck.s.laser="Lever";
        deck.down(1,120,70,0);deck.tick();deck.tick();deck.move(1,70,70);
        expect("D KeyE\nU KeyE\nD KeyE\nU KeyE\n");
        create(GAMEPAD,false);
        for (Geometry.Pad pad:deck.g.pads) {
            if (pad.kind==Geometry.Kind.BUTTON) {
                tap(pad.cx(),pad.cy());
                expect("B "+pad.label+" 1\nB "+pad.label+" 0\n");
            } else {
                deck.down(1,pad.cx(),pad.cy(),0);deck.move(1,pad.cx()+160,pad.cy());deck.reset();
                expect("J "+pad.label+" 32767 0\nJ "+pad.label+" 0 0\n");
            }
        }
    }

    private void pointers() {
        create(ORBIT,false);
        deck.down(3,10,20,0);deck.down(5,400,200,0);deck.down(7,600,200,0);
        deck.up(5,30);deck.move(7,400,-100);deck.moved();deck.reset();
        expect("T 0 5000 5000\nF\nT 0 5000 5000\nT 1 9999 5000\nF\nT 1 9999 5000\nF\nT 1 5000 0\nF\nF\n");
        Deck.Settings tablet=new Deck.Settings(TABLET);
        tablet.width=50;tablet.height=50;tablet.hover=true;
        use(tablet);
        tap(0,0);deck.hover(400,200);deck.down(0,200,100,10);deck.hover(250,180);
        deck.move(0,800,400);deck.reset();
        expect("A 5000 5000\nA 0 0\nD MouseL\nA 9999 9999\nU MouseL\n");
        create(TRACKPAD,false);tap(50,50);
        deck.down(0,60,60,0);deck.down(1,90,90,20);deck.up(0,60);deck.up(1,80);
        expect("D MouseL\nU MouseL\nD MouseR\nU MouseR\n");
        deck.down(0,60,60,0);deck.down(1,90,90,20);deck.move(1,90,126);deck.reset();
        expect("S 0 -1\n");
        deck.down(0,100,370,0);deck.down(1,100,100,0);deck.move(1,120,100);deck.reset();
        expect("D MouseL\nM 27 0\nU MouseL\n");
    }

    private void instruments() {
        create(MIDI,false);
        deck.down(0,50,300,0);deck.down(1,100,100,0);deck.reset();
        expect("D Piano60\nD Piano61\nU Piano60\nU Piano61\n");
        Deck.Settings drums=new Deck.Settings(MIDI);
        drums.drums=true;drums.rows=3;drums.columns=5;
        use(drums);tap(10,380);tap(790,10);
        expect("D Drum36\nU Drum36\nD Drum50\nU Drum50\n");
    }
}
