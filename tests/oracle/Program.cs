// The test oracle for the FLVER importer, built on SoulsFormatsNEXT.
//
//   flveroracle fixtures <folder>        write the synthetic test FLVERs and their JSON readings
//   flveroracle dump <in.flver> <out.json>  write SoulsFormats' reading of any FLVER as JSON
//
// Floats are written through double, so a Python reader gets the exact stored float32 value.

using System.Numerics;
using System.Text;
using System.Text.Json;
using SoulsFormats;

static class Program
{
    static int Main(string[] args)
    {
        if (args.Length == 2 && args[0] == "fixtures")
        {
            Directory.CreateDirectory(args[1]);
            foreach (var (name, flver) in Fixtures.All())
            {
                string path = Path.Combine(args[1], name + ".flver");
                File.WriteAllBytes(path, flver.Write());
                Dump(path, Path.Combine(args[1], name + ".json"));
                Console.WriteLine($"wrote {name}");
            }
            return 0;
        }
        if (args.Length == 3 && args[0] == "dump")
        {
            Dump(args[1], args[2]);
            return 0;
        }
        Console.Error.WriteLine("usage: flveroracle fixtures <folder> | dump <in.flver> <out.json>");
        return 2;
    }

    static FLVER2.FaceSet MainFaceSet(FLVER2.Mesh mesh)
        => mesh.FaceSets.FirstOrDefault(fs => fs.Flags == FLVER2.FaceSet.FSFlags.None);

    static Matrix4x4 World(FLVER2 flver, int index)
    {
        var m = Matrix4x4.Identity;
        for (int j = index; j >= 0 && j < flver.Nodes.Count; j = flver.Nodes[j].ParentIndex)
            m *= flver.Nodes[j].ComputeLocalTransform();
        return m;
    }

    static void Dump(string inPath, string outPath)
    {
        var flver = FLVER2.Read(inPath);
        using var stream = File.Create(outPath);
        using var w = new Utf8JsonWriter(stream);
        w.WriteStartObject();
        w.WriteNumber("version", flver.Header.Version);
        w.WriteBoolean("speedtree", flver.IsSpeedtree());
        w.WriteStartArray("nodes");
        for (int i = 0; i < flver.Nodes.Count; i++)
        {
            var n = flver.Nodes[i];
            w.WriteStartObject();
            w.WriteString("name", n.Name);
            w.WriteNumber("parent", n.ParentIndex);
            // System.Numerics row-vector layout: a point p maps to p * world, translation in M41..M43
            var m = World(flver, i);
            Floats(w, "world", new[] { m.M11, m.M12, m.M13, m.M14, m.M21, m.M22, m.M23, m.M24,
                                       m.M31, m.M32, m.M33, m.M34, m.M41, m.M42, m.M43, m.M44 });
            w.WriteEndObject();
        }
        w.WriteEndArray();
        w.WriteStartArray("meshes");
        foreach (var mesh in flver.Meshes)
        {
            w.WriteStartObject();
            w.WriteBoolean("dynamic", mesh.UseBoneWeights);
            w.WriteNumber("node_index", mesh.NodeIndex);
            w.WriteString("material", flver.Materials[mesh.MaterialIndex].Name);
            w.WriteStartArray("palette");
            foreach (int b in mesh.BoneIndices) w.WriteNumberValue(b);
            w.WriteEndArray();
            var vs = mesh.Vertices;
            w.WriteStartArray("position");
            foreach (var v in vs) Floats(w, null, new[] { v.Position.X, v.Position.Y, v.Position.Z });
            w.WriteEndArray();
            w.WriteStartArray("normal");
            foreach (var v in vs) Floats(w, null, new[] { v.Normal.X, v.Normal.Y, v.Normal.Z });
            w.WriteEndArray();
            w.WriteStartArray("normal_w");
            foreach (var v in vs) w.WriteNumberValue(v.NormalW);
            w.WriteEndArray();
            int uvSets = vs.Count > 0 ? vs[0].UVs.Count : 0;
            w.WriteStartArray("uvs");
            for (int s = 0; s < uvSets; s++)
            {
                w.WriteStartArray();
                foreach (var v in vs) Floats(w, null, new[] { v.UVs[s].X, v.UVs[s].Y });
                w.WriteEndArray();
            }
            w.WriteEndArray();
            int tangentSets = vs.Count > 0 ? vs[0].Tangents.Count : 0;
            w.WriteStartArray("tangents");
            for (int s = 0; s < tangentSets; s++)
            {
                w.WriteStartArray();
                foreach (var v in vs) Floats(w, null, new[] { v.Tangents[s].X, v.Tangents[s].Y, v.Tangents[s].Z, v.Tangents[s].W });
                w.WriteEndArray();
            }
            w.WriteEndArray();
            int colorSets = vs.Count > 0 ? vs[0].Colors.Count : 0;
            w.WriteStartArray("colors");
            for (int s = 0; s < colorSets; s++)
            {
                w.WriteStartArray();
                foreach (var v in vs) Floats(w, null, new[] { v.Colors[s].R, v.Colors[s].G, v.Colors[s].B, v.Colors[s].A });
                w.WriteEndArray();
            }
            w.WriteEndArray();
            w.WriteStartArray("bone_indices");
            foreach (var v in vs)
            {
                w.WriteStartArray();
                for (int k = 0; k < 4; k++) w.WriteNumberValue(v.BoneIndices[k]);
                w.WriteEndArray();
            }
            w.WriteEndArray();
            w.WriteStartArray("bone_weights");
            foreach (var v in vs) Floats(w, null, new[] { v.BoneWeights[0], v.BoneWeights[1], v.BoneWeights[2], v.BoneWeights[3] });
            w.WriteEndArray();
            var fs = MainFaceSet(mesh);
            w.WriteBoolean("has_main_face_set", fs != null);
            var tris = fs == null ? new List<int>() : fs.Triangulate(vs.Count < ushort.MaxValue);
            w.WriteStartArray("triangles");
            int opposed = 0, agreeing = 0;
            for (int i = 0; i + 2 < tris.Count; i += 3)
            {
                w.WriteStartArray();
                w.WriteNumberValue(tris[i]); w.WriteNumberValue(tris[i + 1]); w.WriteNumberValue(tris[i + 2]);
                w.WriteEndArray();
                var a = vs[tris[i]]; var b = vs[tris[i + 1]]; var c = vs[tris[i + 2]];
                float d = Vector3.Dot(a.Normal + b.Normal + c.Normal,
                                      Vector3.Cross(b.Position - a.Position, c.Position - a.Position));
                if (d < 0) opposed++; else if (d > 0) agreeing++;
            }
            w.WriteEndArray();
            // Triangles whose summed vertex normal opposes / agrees with (b - a) x (c - a) in the file's own space
            w.WriteNumber("opposed", opposed);
            w.WriteNumber("agreeing", agreeing);
            w.WriteEndObject();
        }
        w.WriteEndArray();
        w.WriteEndObject();
    }

    static void Floats(Utf8JsonWriter w, string name, float[] values)
    {
        if (name == null) w.WriteStartArray(); else w.WriteStartArray(name);
        foreach (float f in values) w.WriteNumberValue((double)f);
        w.WriteEndArray();
    }
}
