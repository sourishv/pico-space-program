package com.sourishv.impedanceatlas.scene

import com.pico.spatial.core.ecs.BoundingBox
import com.pico.spatial.core.ecs.resource.MeshModel
import com.pico.spatial.core.math.Color4
import com.pico.spatial.core.math.Vector2
import com.pico.spatial.core.math.Vector3
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt

/** Small float-vector helpers so mesh building doesn't allocate SDK objects per step. */
private class V(var x: Float, var y: Float, var z: Float) {
    fun copy() = V(x, y, z)
    operator fun minus(o: V) = V(x - o.x, y - o.y, z - o.z)
    operator fun plus(o: V) = V(x + o.x, y + o.y, z + o.z)
    operator fun times(s: Float) = V(x * s, y * s, z * s)
    fun dot(o: V) = x * o.x + y * o.y + z * o.z
    fun cross(o: V) = V(y * o.z - z * o.y, z * o.x - x * o.z, x * o.y - y * o.x)
    fun len() = sqrt(dot(this))
    fun norm(): V = len().let { if (it < 1e-9f) V(0f, 1f, 0f) else V(x / it, y / it, z / it) }
    fun toVector3() = Vector3(x, y, z)
}

object Geometry {
    /**
     * A closed tube along a polyline with smooth normals. Frames use parallel transport so the tube
     * doesn't twist; both ends are capped so the mesh is watertight.
     */
    fun tube(points: List<Vector3>, radius: Float, sides: Int = 12): MeshModel {
        require(points.size >= 2)
        val p = points.map { V(it.x, it.y, it.z) }
        val n = p.size
        val tangents = List(n) { i ->
            val a = p[max(0, i - 1)]
            val b = p[min(n - 1, i + 1)]
            (b - a).norm()
        }
        var normal = tangents[0].cross(V(0f, 0f, 1f))
        if (normal.len() < 1e-4f) normal = tangents[0].cross(V(0f, 1f, 0f))
        normal = normal.norm()

        val positions = ArrayList<Vector3>(n * sides + 2 * (sides + 1))
        val normals = ArrayList<Vector3>(positions.size)
        val indices = ArrayList<Int>((n - 1) * sides * 6 + sides * 6)
        for (i in 0 until n) {
            val t = tangents[i]
            normal = (normal - t * normal.dot(t)).norm()
            val binormal = t.cross(normal)
            for (k in 0 until sides) {
                val a = (2.0 * Math.PI * k / sides).toFloat()
                val dir = normal * cos(a) + binormal * sin(a)
                positions += (p[i] + dir * radius).toVector3()
                normals += dir.toVector3()
            }
        }
        for (i in 0 until n - 1) {
            for (k in 0 until sides) {
                val a = i * sides + k
                val b = i * sides + (k + 1) % sides
                val c = a + sides
                val d = b + sides
                indices += listOf(a, b, c, b, d, c)
            }
        }
        // Caps: separate vertices so the flat cap gets a flat normal.
        for ((end, sign) in listOf(0 to -1f, n - 1 to 1f)) {
            val t = tangents[end] * sign
            val centre = positions.size
            positions += p[end].toVector3()
            normals += t.toVector3()
            val ringStart = positions.size
            for (k in 0 until sides) {
                positions += positions[end * sides + k]
                normals += t.toVector3()
            }
            for (k in 0 until sides) {
                val a = ringStart + k
                val b = ringStart + (k + 1) % sides
                if (sign > 0) indices += listOf(centre, a, b) else indices += listOf(centre, b, a)
            }
        }
        return MeshModel(positions = positions, triangleIndices = indices, normals = normals)
    }

    /**
     * A rows x cols height-field surface, double-sided (each side has its own vertices and normals),
     * with UVs (u along columns, v along rows) and optional per-vertex colours (linear space).
     */
    fun surface(
        rows: Int,
        cols: Int,
        at: (row: Int, col: Int) -> Vector3,
        colorAt: ((row: Int, col: Int) -> Color4)? = null,
    ): MeshModel {
        val grid = Array(rows) { r -> Array(cols) { c -> at(r, c).let { V(it.x, it.y, it.z) } } }
        fun normalAt(r: Int, c: Int): V {
            val dx = grid[r][min(cols - 1, c + 1)] - grid[r][max(0, c - 1)]
            val dz = grid[min(rows - 1, r + 1)][c] - grid[max(0, r - 1)][c]
            return dz.cross(dx).norm().let { if (it.y < 0) it * -1f else it }
        }
        val positions = ArrayList<Vector3>(rows * cols * 2)
        val normals = ArrayList<Vector3>(rows * cols * 2)
        val uvs = ArrayList<Vector2>(rows * cols * 2)
        val colors = if (colorAt != null) ArrayList<Color4>(rows * cols * 2) else null
        val indices = ArrayList<Int>((rows - 1) * (cols - 1) * 12)
        for (side in 0..1) {
            for (r in 0 until rows) for (c in 0 until cols) {
                positions += grid[r][c].toVector3()
                val nn = normalAt(r, c)
                normals += (if (side == 0) nn else nn * -1f).toVector3()
                uvs += Vector2((c + 0.5f) / cols, (r + 0.5f) / rows)
                colors?.add(colorAt!!(r, c))
            }
            val base = side * rows * cols
            for (r in 0 until rows - 1) for (c in 0 until cols - 1) {
                val a = base + r * cols + c
                val b = a + 1
                val cc = a + cols
                val d = cc + 1
                if (side == 0) indices += listOf(a, cc, b, b, cc, d) else indices += listOf(a, b, cc, b, d, cc)
            }
        }
        return MeshModel(positions = positions, triangleIndices = indices, normals = normals, uv0 = uvs, colors = colors)
    }

    fun bounds(model: MeshModel): BoundingBox {
        var minX = Float.POSITIVE_INFINITY
        var minY = Float.POSITIVE_INFINITY
        var minZ = Float.POSITIVE_INFINITY
        var maxX = Float.NEGATIVE_INFINITY
        var maxY = Float.NEGATIVE_INFINITY
        var maxZ = Float.NEGATIVE_INFINITY
        for (v in model.positions) {
            minX = min(minX, v.x); maxX = max(maxX, v.x)
            minY = min(minY, v.y); maxY = max(maxY, v.y)
            minZ = min(minZ, v.z); maxZ = max(maxZ, v.z)
        }
        return BoundingBox(
            center = Vector3((minX + maxX) / 2f, (minY + maxY) / 2f, (minZ + maxZ) / 2f),
            halfExtent = Vector3((maxX - minX) / 2f, (maxY - minY) / 2f, (maxZ - minZ) / 2f),
        )
    }
}
