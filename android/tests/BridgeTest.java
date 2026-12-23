package org.opencontroller.android;

import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.InputStreamReader;
import java.net.Socket;
import java.net.SocketException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class BridgeTest {
    public static void main(String[] ignored) throws Exception {
        for (String bad : new String[]{"OC2 012345\n", "OC1 999999\n", "OC1 012345\r\n", "OC1 01234",
                                       "OCA 999999\n", "OCA 012345\r\n", "OCA 01234"}) {
            require(greeting(bad) == null, "malformed or mismatched greeting accepted");
        }
        require("OK\n".equals(greeting("OC1 012345\n")), "valid greeting rejected");
        require("OK keyboard\n".equals(greeting("OCA 012345\n")), "missing preview mode");
        for (Layout.Mode mode : Layout.Mode.values()) {
            String code = "012345";
            for (char c : "12GST".toCharArray()) {
                String hello = "OC" + c + " " + code + "\n";
                String actual = ControllerBridge.readGreeting(mode, code, stream(hello)::read);
                if (mode.protocol != c) require(actual == null, "wrong output accepted");
                else require((mode == Layout.Mode.MIDI ? "OK midi\n" : "OK\n").equals(actual), "wrong reply");
            }
            String expected = "OK " + mode.name().toLowerCase(java.util.Locale.ROOT) + "\n";
            require(expected.equals(ControllerBridge.readGreeting(mode,code,stream("OCA 012345\n")::read)), "wrong auto mode");
        }
        DeckTest.run();
        System.out.println("Android explicit and automatic mode greetings passed.");
        if (ignored.length == 0) return;
        require(ignored.length == 1 && "--socket".equals(ignored[0]), "expected --socket");
        CountDownLatch ready = new CountDownLatch(1);
        ArrayBlockingQueue<ControllerBridge.Session> pairs = new ArrayBlockingQueue<>(2);
        ControllerBridge bridge = new ControllerBridge(0, Layout.Mode.KEYBOARD, "012345", (message, session) -> {
            if (message.startsWith("Waiting")) ready.countDown();
            if (session != null) pairs.add(session);
        });
        bridge.start();
        try {
            require(ready.await(2, TimeUnit.SECONDS), "listener not ready");
            int port = bridge.boundPort();
            try (Socket bad = new Socket("127.0.0.1", port)) {
                bad.setSoTimeout(1000);
                send(bad, "OC2 012345\n");
                requireRejected(bad, "OC2 should be rejected");
            }
            try (Socket bad = new Socket("127.0.0.1", port)) {
                bad.setSoTimeout(1000);
                send(bad, "OC1 999999\n");
                requireRejected(bad, "wrong code should be rejected");
            }
            ControllerBridge.Session previous;
            try (Socket first = new Socket("127.0.0.1", port)) {
                first.setSoTimeout(1000);
                send(first, "OCA 012345\n");
                require("OK keyboard".equals(new BufferedReader(new InputStreamReader(
                    first.getInputStream(), StandardCharsets.US_ASCII)).readLine()), "preview discovery failed");
                previous = pairs.poll(1, TimeUnit.SECONDS);
                require(previous != null, "first pairing failed");
            }
            try (Socket desktop = new Socket("127.0.0.1", port)) {
                desktop.setSoTimeout(2200);
                BufferedReader in = new BufferedReader(new InputStreamReader(desktop.getInputStream(), StandardCharsets.US_ASCII));
                send(desktop, "OC1 ");
                send(desktop, "012345\n");
                require("OK".equals(in.readLine()), "missing handshake");
                ControllerBridge.Session current = pairs.poll(1, TimeUnit.SECONDS);
                require(current != null, "connected state not sent");
                // Simulate a delayed main-thread disconnect callback.
                previous.send(Layout.Mode.KEYBOARD, "D KeyK\n");
                previous.send(Layout.Mode.KEYBOARD, "R\n");
                current.send(Layout.Mode.KEYBOARD, "D KeyD\n");
                current.send(Layout.Mode.KEYBOARD, "D KeyF\n");
                current.send(Layout.Mode.TABLET, "A 0 0\n");
                current.send(Layout.Mode.KEYBOARD, "U KeyD\n");
                current.send(Layout.Mode.KEYBOARD, "R\n");
                require("D KeyD".equals(in.readLine()), "first press");
                require("D KeyF".equals(in.readLine()), "simultaneous key press");
                require("U KeyD".equals(in.readLine()), "release");
                require("R".equals(in.readLine()), "release all");
                require("P".equals(in.readLine()), "heartbeat");
                bridge.stop();
                require("R".equals(in.readLine()), "pause release all");
                require(in.readLine() == null, "pause closes socket");
            }
            System.out.println("Android OC1 localhost pairing, frames, heartbeat and shutdown passed.");
        } finally {
            bridge.stop();
        }
    }

    private static void requireRejected(Socket socket, String message) throws Exception {
        try {
            require(socket.getInputStream().read() == -1, message);
        } catch (SocketException reset) {
            // Closing immediately after a bad prefix can reset a socket with unread bytes.
            require(reset.getMessage() != null && reset.getMessage().contains("reset"), message);
        }
    }

    private static ByteArrayInputStream stream(String line) {
        return new ByteArrayInputStream(line.getBytes(StandardCharsets.US_ASCII));
    }

    private static String greeting(String line) throws Exception {
        return ControllerBridge.readGreeting(Layout.Mode.KEYBOARD,"012345", stream(line)::read);
    }

    private static void send(Socket socket, String frame) throws Exception {
        socket.getOutputStream().write(frame.getBytes(StandardCharsets.US_ASCII));
        socket.getOutputStream().flush();
    }

    private static void require(boolean pass, String message) {
        if (!pass) throw new AssertionError(message);
    }
}
