package com.phoneencoder.app

import android.graphics.BitmapFactory
import android.media.*
import android.view.Surface
import java.io.DataInputStream
import java.net.ServerSocket
import java.net.Socket
import java.nio.ByteBuffer
import java.util.concurrent.atomic.AtomicBoolean

/** Prototype receiver. Video input is JPEG frames; final H.264 encoding occurs on Android. */
class Receiver(private val report: (String) -> Unit) {
    private val running = AtomicBoolean(false)
    private var videoServer: ServerSocket? = null
    private var audioServer: ServerSocket? = null
    private var videoThread: Thread? = null
    private var audioThread: Thread? = null
    fun start() {
        if (!running.compareAndSet(false, true)) return
        videoThread = Thread { acceptVideo() }.also { it.start() }
        audioThread = Thread { acceptAudio() }.also { it.start() }
    }
    fun stop() {
        running.set(false)
        try { videoServer?.close() } catch (_: Exception) {}
        try { audioServer?.close() } catch (_: Exception) {}
        videoThread?.interrupt()
        audioThread?.interrupt()
        try { videoThread?.join(1000); audioThread?.join(1000) } catch (_: InterruptedException) { Thread.currentThread().interrupt() }
        videoServer = null; audioServer = null
        videoThread = null; audioThread = null
    }

    private fun acceptVideo() {
        try {
            videoServer = ServerSocket(5000)
            report("Waiting for Windows video sender on port 5000")
            while (running.get()) {
                val socket = videoServer!!.accept()
                socket.tcpNoDelay = true
                report("Video sender connected; Android H.264 encoder prototype active")
                handleVideo(socket)
            }
        } catch (e: Exception) { if (running.get()) report("Video listener: ${e.message}") }
    }

    private fun readInt(input: DataInputStream): Int = input.readInt()
    private fun handleVideo(socket: Socket) {
        socket.use { s ->
            val input = DataInputStream(s.getInputStream())
            // This first scaffold validates and decodes incoming frames. The next implementation
            // stage connects decoded bitmaps to a MediaCodec input Surface and muxes MP4.
            var count = 0L
            while (running.get()) {
                val size = try { readInt(input) } catch (_: Exception) { break }
                if (size <= 0 || size > 8 * 1024 * 1024) throw IllegalStateException("Invalid JPEG frame size: $size")
                input.readLong() // sender monotonic timestamp
                val bytes = ByteArray(size); input.readFully(bytes)
                val bitmap = BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
                bitmap?.recycle()
                count++
                if (count % 60L == 0L) report("Receiving frames: $count (MP4 encoder/muxer integration pending)")
            }
        }
    }

    private fun acceptAudio() {
        try {
            audioServer = ServerSocket(5001)
            report("Audio listener ready on port 5001")
            while (running.get()) {
                val socket = audioServer!!.accept()
                socket.tcpNoDelay = true
                handleAudio(socket)
            }
        } catch (e: Exception) { if (running.get()) report("Audio listener: ${e.message}") }
    }
    private fun handleAudio(socket: Socket) {
        socket.use { s ->
            val input = DataInputStream(s.getInputStream())
            var bytes = 0L
            while (running.get()) {
                val size = try { input.readInt() } catch (_: Exception) { break }
                if (size <= 0 || size > 1024 * 1024) throw IllegalStateException("Invalid PCM block")
                val timestampNs = input.readLong() // sender monotonic timestamp
                val block = ByteArray(size); input.readFully(block); bytes += size
                // PCM16 stereo 48 kHz received. AAC encoder + MP4 muxer integration is still pending.
            }
            report("Audio connection closed; received ${bytes / 1024} KiB PCM")
        }
    }
}
