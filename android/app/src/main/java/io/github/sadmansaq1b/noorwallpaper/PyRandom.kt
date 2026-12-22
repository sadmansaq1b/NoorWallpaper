package io.github.sadmansaq1b.noorwallpaper

import java.math.BigInteger
import java.security.MessageDigest

/** Python's random.Random(text).choice(list), so phones and computers make the same picks. */
class PyRandom(seed: String) {
    private val mt = IntArray(624)
    private var at = 624

    init {
        val text = seed.toByteArray()
        val bytes = text + MessageDigest.getInstance("SHA-512").digest(text)
        var n = BigInteger(1, bytes)
        val key = ArrayList<Int>()
        while (n.signum() != 0) {
            key.add(n.toInt())  // the lowest 32 bits
            n = n.shiftRight(32)
        }
        mt[0] = 19650218
        for (i in 1 until 624) mt[i] = 1812433253 * (mt[i - 1] xor (mt[i - 1] ushr 30)) + i
        var i = 1
        var j = 0
        repeat(maxOf(624, key.size)) {
            mt[i] = (mt[i] xor ((mt[i - 1] xor (mt[i - 1] ushr 30)) * 1664525)) + key[j] + j
            if (++i >= 624) { mt[0] = mt[623]; i = 1 }
            if (++j >= key.size) j = 0
        }
        repeat(623) {
            mt[i] = (mt[i] xor ((mt[i - 1] xor (mt[i - 1] ushr 30)) * 1566083941)) - i
            if (++i >= 624) { mt[0] = mt[623]; i = 1 }
        }
        mt[0] = Int.MIN_VALUE
    }

    private fun next(): Int {
        if (at == 624) {
            for (k in 0 until 624) {
                val y = (mt[k] and Int.MIN_VALUE) or (mt[(k + 1) % 624] and Int.MAX_VALUE)
                mt[k] = mt[(k + 397) % 624] xor (y ushr 1) xor (if (y and 1 != 0) 0x9908b0df.toInt() else 0)
            }
            at = 0
        }
        var y = mt[at++]
        y = y xor (y ushr 11)
        y = y xor ((y shl 7) and 0x9d2c5680.toInt())
        y = y xor ((y shl 15) and 0xefc60000.toInt())
        return y xor (y ushr 18)
    }

    fun <T> choice(items: List<T>): T {
        val bits = 32 - Integer.numberOfLeadingZeros(items.size)
        while (true) {
            val r = next() ushr (32 - bits)
            if (r < items.size) return items[r]
        }
    }
}
