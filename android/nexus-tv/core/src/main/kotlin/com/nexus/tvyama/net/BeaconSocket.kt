package com.nexus.tvyama.net

import java.net.DatagramSocket
import java.net.InetSocketAddress

/** PC beacon'ını dinleyen UDP soketi (yayın paketlerini alır, 1 sn zaman aşımı). */
fun openBeaconSocket(port: Int): DatagramSocket =
    DatagramSocket(null).apply {
        reuseAddress = true
        broadcast = true
        soTimeout = 1000
        bind(InetSocketAddress(port))
    }
