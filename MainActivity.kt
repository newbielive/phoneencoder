package com.phoneencoder.app

import android.app.Activity
import android.os.Bundle
import android.graphics.Color
import android.view.Gravity
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView

class MainActivity : Activity() {
    private lateinit var status: TextView
    private var receiver: Receiver? = null
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val layout = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER; setPadding(28, 28, 28, 28) }
        val title = TextView(this).apply { text = "PhoneEncoder"; textSize = 28f; setTextColor(Color.BLACK) }
        status = TextView(this).apply { text = "Stopped"; textSize = 16f; setPadding(0, 24, 0, 24) }
        val start = Button(this).apply { text = "Start receiver"; setOnClickListener { startReceiver() } }
        val stop = Button(this).apply { text = "Stop receiver"; setOnClickListener { receiver?.stop(); receiver = null; status.text = "Stopped" } }
        layout.addView(title); layout.addView(status); layout.addView(start); layout.addView(stop)
        setContentView(layout)
    }
    private fun startReceiver() {
        if (receiver != null) return
        receiver = Receiver { msg -> runOnUiThread { status.text = msg } }.also { it.start() }
        status.text = "Starting listeners on TCP 5000 (video) and 5001 (audio)…"
    }
    override fun onDestroy() { receiver?.stop(); super.onDestroy() }
}
