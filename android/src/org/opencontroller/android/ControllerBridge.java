package org.opencontroller.android;

import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Locale;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;

final class ControllerBridge {
    static final int PORT = 47823;
    private static final String END = "";
    interface Status { void changed(String message, Session session); }

    private final int port;
    private final String code;
    private final Status status;
    private ServerSocket server;
    private Socket peer;
    private ArrayBlockingQueue<String> output;
    private boolean stopped;

    ControllerBridge(int port, Status status) {
        this(port, String.format(Locale.ROOT, "%06d", new SecureRandom().nextInt(1_000_000)), status);
    }

    ControllerBridge(int port, String code, Status status) {
        this.port = port;
        this.code = code;
        this.status = status;
    }

    String code() { return code; }
    synchronized int boundPort() { return server == null ? 0 : server.getLocalPort(); }
    void start() { worker("OC listener", this::listen); }

    private void listen() {
        try (ServerSocket listener = new ServerSocket()) {
            synchronized (this) {
                if (stopped) return;
                listener.setReuseAddress(true);
                listener.bind(new InetSocketAddress(InetAddress.getByAddress(new byte[]{127, 0, 0, 1}), port));
                server = listener;
                status.changed("Waiting for USB companion", null);
            }
            while (!isStopped()) {
                Socket socket = listener.accept();
                synchronized (this) {
                    if (stopped) {
                        close(socket);
                        break;
                    }
                    peer = socket;
                }
                serve(socket);
            }
        } catch (IOException ignored) {
            synchronized (this) {
                if (!stopped) status.changed("USB listener unavailable", null);
            }
        }
    }

    private void serve(Socket socket) {
        try {
            socket.setTcpNoDelay(true);
            socket.setSoTimeout(4000);
            InputStream in = socket.getInputStream();
            OutputStream out = socket.getOutputStream();
            long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(4);
            String reply = readGreeting(code, () -> {
                long remaining = deadline - System.nanoTime();
                if (remaining <= 0) return -1;
                socket.setSoTimeout((int) Math.max(1, TimeUnit.NANOSECONDS.toMillis(remaining)));
                return in.read();
            });
            if (reply == null) return;
            socket.setSoTimeout(0);
            synchronized (this) {
                if (stopped || peer != socket) return;
                output = new ArrayBlockingQueue<>(96);
                output.add(reply);
                ArrayBlockingQueue<String> frames = output;
                worker("OC writer", () -> writeFrames(socket, out, frames));
                status.changed("USB companion connected", new Session(frames));
            }
            // The desktop sends no further bytes after authentication.
            if (in.read() != -1) throw new EOFException("unexpected desktop input");
        } catch (IOException ignored) {
            // The host releases held keys on EOF or heartbeat timeout.
        } finally {
            close(socket);
            synchronized (this) {
                if (peer == socket) {
                    peer = null;
                    ArrayBlockingQueue<String> frames = output;
                    output = null;
                    if (frames != null) { frames.clear(); frames.offer(END); }
                    if (!stopped) status.changed("Waiting for USB companion", null);
                }
            }
        }
    }

    private void writeFrames(Socket socket, OutputStream out, ArrayBlockingQueue<String> frames) {
        try {
            while (true) {
                String frame = frames.poll(1, TimeUnit.SECONDS);
                if (END.equals(frame)) return;
                out.write((frame == null ? "P\n" : frame).getBytes(StandardCharsets.US_ASCII));
                out.flush();
            }
        } catch (IOException | InterruptedException ignored) {
            // Closing the socket makes the peer release all of its held keys.
        } finally {
            close(socket);
        }
    }

    interface ByteReader { int read() throws IOException; }

    static String readGreeting(String code, ByteReader in) throws IOException {
        if (in.read() != 'O' || in.read() != 'C') return null;
        int mode = in.read();
        if (mode != '1' && mode != 'A') return null;
        for (byte expected : (" " + code + "\n").getBytes(StandardCharsets.US_ASCII)) {
            if (in.read() != expected) return null;
        }
        return mode == 'A' ? "OK keyboard\n" : "OK\n";
    }

    static String keyFrame(String key, boolean down) {
        switch (key) {
            case "KeyD": case "KeyF": case "KeyJ": case "KeyK":
                return (down ? "D " : "U ") + key + "\n";
            default: return null;
        }
    }

    // UI callbacks can lag behind a reconnect. Only the session that received
    // a touch may send it, even if another desktop has already paired.
    final class Session {
        private final ArrayBlockingQueue<String> frames;

        private Session(ArrayBlockingQueue<String> frames) { this.frames = frames; }

        void key(String key, boolean down) {
            String frame = keyFrame(key, down);
            if (frame != null) emit(frame);
        }

        void releaseAll() { emit("R\n"); }

        private void emit(String frame) {
            synchronized (ControllerBridge.this) {
                if (!stopped && output == frames && !frames.offer(frame)) close(peer);
            }
        }
    }

    synchronized void stop() {
        if (stopped) return;
        stopped = true;
        close(server);
        final Socket socket = peer;
        if (output != null && socket != null) {
            // End shortly even if the desktop stops reading. EOF also releases the keys.
            output.clear();
            output.offer("R\n");
            output.offer(END);
            worker("OC close deadline", () -> {
                try { Thread.sleep(200); } catch (InterruptedException ignored) { }
                close(socket);
            });
        } else {
            close(socket);
        }
    }

    private synchronized boolean isStopped() { return stopped; }

    private static void worker(String name, Runnable function) {
        Thread thread = new Thread(function, name);
        thread.setDaemon(true);
        thread.start();
    }

    private static void close(java.io.Closeable item) {
        if (item != null) try { item.close(); } catch (IOException ignored) { }
    }
}
