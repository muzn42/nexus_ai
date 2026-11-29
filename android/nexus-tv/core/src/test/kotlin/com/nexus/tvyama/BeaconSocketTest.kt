package com.nexus.tvyama

import com.nexus.tvyama.net.openBeaconSocket
import com.nexus.tvyama.proto.parseBeacon
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.ServerSocket

class BeaconSocketTest {
    private fun freePort(): Int = ServerSocket(0).use { it.localPort }

    @Test
    fun bindsToRequestedPortAndReceivesBeacon() {
        val port = freePort()
        openBeaconSocket(port).use { s ->
            assertEquals(port, s.localPort)   // hata: soketin kendi 'port' özelliği (-1) kullanılıyordu
            val data = """{"app":"nexus","v":1,"port":47820,"name":"PC"}""".toByteArray()
            DatagramSocket().use { it.send(DatagramPacket(data, data.size, InetAddress.getLoopbackAddress(), port)) }
            val buf = ByteArray(2048)
            val p = DatagramPacket(buf, buf.size)
            s.receive(p)
            assertNotNull(parseBeacon(p.data.copyOf(p.length)))
        }
    }
}
