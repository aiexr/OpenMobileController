import Foundation
import Network
import Security

/// Runs on the main queue with the foreground scene. Never opens a LAN listener.
final class ControllerTransport {
    private enum Phase {
        case stopped, starting, listening, pairing, connected, failed
    }

    let code = ControllerTransport.makeCode()
    private(set) var connected = false
    var onStatus: ((String, Bool) -> Void)?
    private(set) var mode: PointerMode = .keyboard
    private var listener: NWListener?
    private var peer: NWConnection?
    private var drainingPeer: NWConnection?
    private var incoming = Data()
    private var timer: DispatchSourceTimer?
    private var pairTimeout: DispatchWorkItem?
    private var pendingSends = 0
    private var hover = PencilHover()
    private var retryAfter = DispatchTime.now()

    private static func makeCode() -> String {
        // Rejection sampling avoids modulo bias, even though the code has a
        // small search space and is not used on an untrusted network.
        let range: UInt64 = 1_000_000
        let limit = (UInt64(UInt32.max) + 1) / range * range
        while true {
            var word: UInt32 = 0
            guard SecRandomCopyBytes(kSecRandomDefault, MemoryLayout<UInt32>.size, &word) == errSecSuccess else {
                return String(format: "%06d", Int.random(in: 0..<1_000_000))
            }
            if UInt64(word) < limit {
                return String(format: "%06d", Int(UInt64(word) % range))
            }
        }
    }

    func start() {
        guard listener == nil else { return }
        publish(.starting, "Starting USB listener…")
        let tcp = NWProtocolTCP.Options()
        tcp.noDelay = true
        let parameters = NWParameters(tls: nil, tcp: tcp)
        parameters.requiredLocalEndpoint = .hostPort(
            host: NWEndpoint.Host("127.0.0.1"), port: NWEndpoint.Port(rawValue: 47823)!
        )
        // USB forwarding arrives on loopback. A local-link filter can reject
        // these connections before the listener receives the pairing code.
        parameters.requiredInterfaceType = .loopback

        do {
            let listener = try NWListener(using: parameters)
            self.listener = listener
            listener.stateUpdateHandler = { [weak self, weak listener] state in
                guard let self, let listener, self.listener === listener else { return }
                switch state {
                case .ready:
                    if self.peer == nil {
                        self.publish(.listening, self.waitingMessage)
                    }
                case .failed:
                    self.stop()
                    self.publish(.failed, "USB listener unavailable. Reopen the app.")
                default:
                    break
                }
            }
            listener.newConnectionHandler = { [weak self, weak listener] connection in
                guard let self, let listener, self.listener === listener else {
                    connection.cancel()
                    return
                }
                self.accept(connection)
            }
            listener.start(queue: .main)
        } catch {
            publish(.failed, "USB listener unavailable. Reopen the app.")
        }
    }

    func stop() {
        finishPeer()
        listener?.cancel()
        listener = nil
        publish(.stopped, "USB listener paused")
    }

    func selectMode(_ next: PointerMode) {
        guard mode != next else { return }
        finishPeer()
        mode = next
        if listener != nil { publish(.listening, waitingMessage) }
    }

    private var waitingMessage: String {
        switch mode {
        case .keyboard: return "Waiting for USB companion"
        case .trackpad: return "Connect desktop in Trackpad mode"
        case .tablet: return "Connect desktop in Tablet mode"
        case .orbit: return "Connect desktop in Orbit mode"
        case .slider: return "Connect desktop in Air Bar mode"
        case .midi: return "Connect desktop in MIDI mode"
        case .gamepad: return "Connect desktop in Gamepad mode"
        }
    }

    private func finishPeer() {
        let previous = peer
        let needsRelease = connected
        clearPeer()
        if needsRelease, let previous {
            // Best effort. The receiver also neutralizes input on EOF,
            // timeout and protocol failure.
            drainingPeer = previous
            let close = { [weak self, weak previous] in
                guard let previous, self?.drainingPeer === previous else { return }
                previous.cancel()
                self?.drainingPeer = nil
            }
            previous.send(content: Data("R\n".utf8), completion: .contentProcessed { _ in close() })
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.2, execute: close)
        } else {
            previous?.cancel()
        }
    }

    private func supportsButton(_ key: String) -> Bool {
        let mouse = key == "MouseL" || key == "MouseR"
        switch mode {
        case .keyboard: return !mouse
        case .trackpad, .tablet: return mouse
        case .gamepad, .midi, .slider, .orbit: return false
        }
    }

    func down(_ key: String) { if supportsButton(key) { emit("D \(key)\n") } }
    func up(_ key: String) { if supportsButton(key) { emit("U \(key)\n") } }

    func pointerFrame(_ frame: PointerFrame) {
        switch (mode, frame) {
        case (.trackpad, .move), (.trackpad, .scroll), (.tablet, .absolute):
            emit(frame.wire)
        default: break
        }
    }

    func pencilHover(_ frame: PointerFrame?) {
        guard mode == .tablet, connected else { return }
        hover.update(frame)
        flushHover()
    }

    private func flushHover() {
        guard mode == .tablet, connected, let frame = hover.takeIfReady(pendingSends: pendingSends) else { return }
        emit(frame.wire)
    }

    func orbitFrame(_ frame: String) {
        if mode == .orbit { emit(frame) }
    }

    func slider(_ state: SliderState) {
        if mode == .slider { emit(state.wire) }
    }

    func midiNote(_ instrument: MIDIInstrument, note: Int, down: Bool) {
        if mode == .midi { emit(instrument.wire(note: note, down: down)) }
    }

    func gamepadFrame(_ frame: GamepadFrame) {
        if mode == .gamepad { emit(frame.wire) }
    }

    // OC1/OC2 use R as an in-session reset. In OCG it ends the session;
    // the gamepad surface resets in place with individual neutral frames.
    func releaseAll() {
        hover = PencilHover()
        if mode != .gamepad { emit("R\n") }
    }

    private func accept(_ connection: NWConnection) {
        guard listener != nil, peer == nil, drainingPeer == nil, DispatchTime.now() >= retryAfter else {
            connection.cancel()
            return
        }
        peer = connection
        incoming.removeAll(keepingCapacity: true)
        publish(.pairing, "Checking pairing code…")
        let timeout = DispatchWorkItem { [weak self, weak connection] in
            guard let self, let connection, self.peer === connection, !self.connected else { return }
            self.disconnect(connection, badCode: true)
        }
        pairTimeout = timeout
        DispatchQueue.main.asyncAfter(deadline: .now() + 4, execute: timeout)
        connection.stateUpdateHandler = { [weak self, weak connection] state in
            guard let self, let connection, self.peer === connection else { return }
            switch state {
            case .ready:
                self.receiveCode(connection)
            case .failed, .cancelled:
                self.disconnect(connection)
            default:
                break
            }
        }
        connection.start(queue: .main)
    }

    private func receiveCode(_ connection: NWConnection) {
        let expected = Data(mode.greeting(code: code).utf8)
        connection.receive(minimumIncompleteLength: 1, maximumLength: expected.count + 1) { [weak self, weak connection] data, _, eof, error in
            guard let self, let connection, self.peer === connection else { return }
            if eof || error != nil {
                self.disconnect(connection)
                return
            }
            guard let data, !data.isEmpty else {
                self.disconnect(connection)
                return
            }
            self.incoming.append(data)
            let response: String
            switch self.mode.pairing(self.incoming, code: self.code) {
            case .waiting:
                self.receiveCode(connection)
                return
            case .rejected:
                self.disconnect(connection, badCode: true)
                return
            case .accepted(let reply):
                response = reply
            }

            self.pairTimeout?.cancel()
            self.pairTimeout = nil
            // Queue OK first, so even touches handled immediately afterward
            // cannot overtake the handshake in the TCP stream.
            self.write(response, to: connection)
            self.publish(.connected, "USB companion connected")
            self.startHeartbeat()
            self.watchForClose(connection)
        }
    }

    private func watchForClose(_ connection: NWConnection) {
        // The desktop sends nothing after its initial handshake. Any readable
        // data, EOF, or failure after pairing is a reason to fail closed.
        connection.receive(minimumIncompleteLength: 1, maximumLength: 1) { [weak self, weak connection] _, _, _, _ in
            guard let self, let connection, self.peer === connection else { return }
            self.disconnect(connection)
        }
    }

    private func startHeartbeat() {
        let timer = DispatchSource.makeTimerSource(queue: .main)
        // Stationary touches still need periodic updates on Windows.
        let interval: DispatchTimeInterval = mode == .orbit ? .milliseconds(33) : .seconds(1)
        timer.schedule(deadline: .now() + interval, repeating: interval)
        timer.setEventHandler { [weak self] in self?.emit("P\n") }
        self.timer = timer
        timer.resume()
    }

    private func emit(_ line: String) {
        guard connected, let peer else { return }
        write(line, to: peer)
    }

    private func write(_ line: String, to connection: NWConnection) {
        guard pendingSends < 128 else {
            disconnect(connection)
            return
        }
        pendingSends += 1
        connection.send(content: Data(line.utf8), completion: .contentProcessed { [weak self, weak connection] error in
            guard let self, let connection, self.peer === connection else { return }
            self.pendingSends -= 1
            if error != nil {
                self.disconnect(connection)
            } else {
                self.flushHover()
            }
        })
    }

    private func disconnect(_ connection: NWConnection, badCode: Bool = false) {
        guard peer === connection else { return }
        clearPeer()
        if badCode { retryAfter = .now() + 1 }
        connection.cancel()
        publish(.listening, badCode ? "Check pairing code and desktop mode" : waitingMessage)
    }

    private func clearPeer() {
        hover = PencilHover()
        peer = nil
        pendingSends = 0
        incoming.removeAll(keepingCapacity: true)
        pairTimeout?.cancel()
        pairTimeout = nil
        timer?.cancel()
        timer = nil
    }

    private func publish(_ phase: Phase, _ message: String) {
        connected = phase == .connected
        onStatus?(message, connected)
    }
}
