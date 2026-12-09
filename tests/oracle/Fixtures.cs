// The synthetic test FLVERs. They hold no game data: every value is made up here.

using System.Numerics;
using SoulsFormats;
using LT = SoulsFormats.FLVER.LayoutType;
using LS = SoulsFormats.FLVER.LayoutSemantic;
using FS = SoulsFormats.FLVER2.FaceSet.FSFlags;

static class Fixtures
{
    public static IEnumerable<(string, FLVER2)> All()
    {
        yield return ("layouts", Layouts());
        yield return ("static", Static());
        yield return ("skinned_zero", SkinnedZero());
        yield return ("facesets", FaceSets());
        yield return ("degenerate", Degenerate());
        yield return ("nofaces", NoFaces());
        yield return ("doubled", Doubled());
        yield return ("bones", Bones());
        yield return ("palette", Palette());
        yield return ("palette_new", PaletteNew());
        yield return ("speedtree", SpeedTree());
        yield return ("precision", Precision());
    }

    // --- building blocks ---

    static FLVER2 New(int version = 0x2001A, int nodes = 4)
    {
        var f = new FLVER2();
        f.Header.Version = version;
        f.Header.Unicode = true;
        f.Skeletons = new FLVER2.SkeletonSet();
        for (int i = 0; i < nodes; i++)
            f.Nodes.Add(new FLVER.Node { Name = $"node{i}", Translation = new Vector3(0.1f * i, 0.2f * i, 0.05f * i) });
        f.Materials.Add(new FLVER2.Material("mat", "x.mtd", 0));
        return f;
    }

    static int Layout(FLVER2 f, params (LT, LS)[] members)
    {
        var l = new FLVER2.BufferLayout();
        foreach (var (t, s) in members) l.Add(new FLVER.LayoutMember(t, s, 0, 0));
        f.BufferLayouts.Add(l);
        return f.BufferLayouts.Count - 1;
    }

    // Vertex i of a mesh, with values that differ per vertex and survive the packed types
    static FLVER.Vertex Vertex(int i)
    {
        var v = new FLVER.Vertex(2, 2, 1);
        // Not on one line for any three consecutive vertices, so every triangle has an area
        v.Position = new Vector3(0.5f * i + 0.125f, 0.25f * (i * i % 5), -0.375f * (i % 2));
        float a = 0.4f * i;
        v.Normal = Vector3.Normalize(new Vector3(MathF.Cos(a), 0.5f, MathF.Sin(a)));
        v.NormalW = 0;
        v.UVs.Add(new Vector3(0.125f * i, 1.0f - 0.25f * i, 0));
        v.UVs.Add(new Vector3(0.5f + 0.0625f * i, 0.0625f * i, 0));
        v.Tangents.Add(new Vector4(1, 0, 0, -1));
        v.Tangents.Add(new Vector4(0, 0, 1, 1));
        v.Bitangent = new Vector4(0, 0, 1, 1);
        v.Colors.Add(new FLVER.VertexColor(1.0f, 0.5f, 0.25f, 0.75f));
        v.BoneIndices[0] = i % 4; v.BoneIndices[1] = (i + 1) % 4; v.BoneIndices[2] = 0; v.BoneIndices[3] = 0;
        v.BoneWeights[0] = 0.75f; v.BoneWeights[1] = 0.25f; v.BoneWeights[2] = 0; v.BoneWeights[3] = 0;
        return v;
    }

    static FLVER2.Mesh Mesh(FLVER2 f, int vertexCount, List<int> triangles, bool dynamic = true, params int[] layouts)
    {
        var m = new FLVER2.Mesh { MaterialIndex = 0, NodeIndex = 0, UseBoneWeights = dynamic };
        for (int i = 0; i < vertexCount; i++) m.Vertices.Add(Vertex(i));
        if (triangles != null) m.FaceSets.Add(new FLVER2.FaceSet(FS.None, false, true, 0, triangles));
        foreach (int l in layouts) m.VertexBuffers.Add(new FLVER2.VertexBuffer(l));
        f.Meshes.Add(m);
        return m;
    }

    static readonly (LT, LS)[] Basic = { (LT.Float3, LS.Position), (LT.UByte4, LS.Normal), (LT.Short2, LS.UV),
                                         (LT.UByte4, LS.BoneIndices), (LT.UByte4Norm, LS.BoneWeights) };

    // --- the fixtures ---

    // One mesh per semantic and type pair that SoulsFormats' Vertex.Read handles
    static FLVER2 Layouts()
    {
        var f = New();
        var pairs = new (LS, LT[])[]
        {
            (LS.Position, new[] { LT.Float3, LT.Float4 }),
            (LS.BoneWeights, new[] { LT.Color, LT.UByte4Norm, LT.Short4, LT.Short4Norm }),
            (LS.BoneIndices, new[] { LT.UByte4, LT.UShort2, LT.UShort4, LT.Byte4E, LT.Byte4 }),
            (LS.Normal, new[] { LT.Float3, LT.Float4, LT.Color, LT.UByte4, LT.Byte4, LT.UByte4Norm, LT.Short4Norm,
                                LT.Half4, LT.Byte4E, LT.UShort4 }),
            (LS.UV, new[] { LT.Float2, LT.Float3, LT.Float4, LT.Color, LT.UByte4, LT.Byte4, LT.UByte4Norm, LT.Short2,
                            LT.Half2, LT.Short4, LT.Half4 }),
            (LS.Tangent, new[] { LT.Float4, LT.Color, LT.UByte4, LT.UByte4Norm, LT.Byte4Norm, LT.Short4Norm, LT.Byte4E }),
            (LS.Bitangent, new[] { LT.Color, LT.UByte4, LT.UByte4Norm, LT.Byte4E }),
            (LS.VertexColor, new[] { LT.Float4, LT.Color, LT.UByte4Norm }),
        };
        // A Byte4E tangent after the tested member: its offset (from the tested member's size) is checked by readers,
        // and a wrong size shows as a wrong offset
        foreach (var (s, types) in pairs)
            foreach (var t in types)
            {
                int l = s == LS.Position
                    ? Layout(f, (t, s), (LT.Byte4E, LS.Tangent))
                    : Layout(f, (LT.Float3, LS.Position), (t, s), (LT.Byte4E, LS.Tangent));
                Mesh(f, 3, new List<int> { 0, 1, 2 }, true, l);
            }
        return f;
    }

    // Static meshes: each vertex belongs to the node named by its normal W, in that node's space
    static FLVER2 Static()
    {
        var f = New(nodes: 0);
        f.Nodes.Add(new FLVER.Node { Name = "root", Translation = new Vector3(0, 1, 0), Rotation = new Vector3(0.3f, 0.2f, 0.1f) });
        f.Nodes.Add(new FLVER.Node { Name = "child", ParentIndex = 0, Translation = new Vector3(0.5f, 0, 0),
                                     Rotation = new Vector3(0, 0.7f, 0), Scale = new Vector3(2, 2, 2) });
        f.Nodes.Add(new FLVER.Node { Name = "mirrored", Translation = new Vector3(0, 0, 1), Scale = new Vector3(-1, 1, 1) });
        f.Nodes[0].FirstChildIndex = 1;
        int l = Layout(f, Basic);
        var m = Mesh(f, 10, new List<int> { 0, 1, 2, 3, 4, 5, 6, 7, 8 }, false, l);
        for (int i = 0; i < 10; i++) { m.Vertices[i].NormalW = i / 3; m.Vertices[i].BoneWeights[0] = 0; m.Vertices[i].BoneWeights[1] = 0; }
        // vertex 9 is not in a triangle; its W is out of range, so BoneIndices[0] names its node
        m.Vertices[9].NormalW = 200;
        m.Vertices[9].BoneIndices[0] = 1;
        return f;
    }

    // Skinned vertices whose weights are all zero
    static FLVER2 SkinnedZero()
    {
        var f = New();
        var m = Mesh(f, 6, new List<int> { 0, 1, 2, 3, 4, 5 }, true, Layout(f, Basic));
        for (int i = 3; i < 6; i++) { m.Vertices[i].BoneWeights[0] = 0; m.Vertices[i].BoneWeights[1] = 0; m.Vertices[i].NormalW = 2; }
        m.Vertices[5].NormalW = 200;
        m.Vertices[5].BoneIndices[0] = 3;
        return f;
    }

    // Face sets: the main one is not first; a strip with restarts; LOD, LodLevelEx and motion-blur copies
    static FLVER2 FaceSets()
    {
        var f = New();
        int l = Layout(f, Basic);
        var m = Mesh(f, 6, null, true, l);
        m.FaceSets.Add(new FLVER2.FaceSet(FS.LodLevelEx, false, true, 0, new List<int> { 0, 1, 2 }));
        m.FaceSets.Add(new FLVER2.FaceSet(FS.None, true, true, 0, new List<int> { 0, 1, 2, 3, 0xFFFF, 2, 3, 4, 5 }));
        m.FaceSets.Add(new FLVER2.FaceSet(FS.LodLevel1, false, true, 0, new List<int> { 0, 1, 2 }));
        m.FaceSets.Add(new FLVER2.FaceSet(FS.LodLevel2, false, true, 0, new List<int> { 0, 1, 2 }));
        m.FaceSets.Add(new FLVER2.FaceSet(FS.MotionBlur, false, true, 0, new List<int> { 0, 1, 2, 3, 4, 5 }));
        Mesh(f, 4, new List<int> { 0, 1, 2, 2, 1, 3 }, true, l);
        return f;
    }

    // Degenerate triangles: a mesh made only of them (as mods hide meshes), and one with some
    static FLVER2 Degenerate()
    {
        var f = New();
        int l = Layout(f, Basic);
        Mesh(f, 4, new List<int> { 1, 1, 1, 1, 1, 1, 1, 1, 1 }, true, l);
        Mesh(f, 4, new List<int> { 0, 1, 2, 1, 1, 2, 2, 3, 0, 3, 3, 3 }, true, l);
        return f;
    }

    // A mesh with no face set, between two that have one
    static FLVER2 NoFaces()
    {
        var f = New();
        int l = Layout(f, Basic);
        Mesh(f, 3, new List<int> { 0, 1, 2 }, true, l);
        Mesh(f, 3, null, true, l);
        Mesh(f, 3, new List<int> { 0, 2, 1 }, true, l);
        return f;
    }

    // Position in two vertex buffers, and one UV set in each
    static FLVER2 Doubled()
    {
        var f = New();
        int a = Layout(f, (LT.Float3, LS.Position), (LT.UByte4, LS.Normal), (LT.Short2, LS.UV));
        int b = Layout(f, (LT.Float3, LS.Position), (LT.Short2, LS.UV), (LT.UByte4, LS.BoneIndices), (LT.UByte4Norm, LS.BoneWeights));
        Mesh(f, 4, new List<int> { 0, 1, 2, 2, 1, 3 }, true, a, b);
        return f;
    }

    // Bones: three roots not linked as siblings, duplicate names, scale, a node on its parent's position
    static FLVER2 Bones()
    {
        var f = New(nodes: 0);
        f.Nodes.Add(new FLVER.Node { Name = "rootA", Translation = new Vector3(0, 1, 0), FirstChildIndex = 1 });
        f.Nodes.Add(new FLVER.Node { Name = "dup", ParentIndex = 0, Rotation = new Vector3(0, 0, 0.5f) });
        f.Nodes.Add(new FLVER.Node { Name = "rootB", Translation = new Vector3(1, 0, 0), Rotation = new Vector3(0.2f, 0.4f, 0.6f), FirstChildIndex = 3 });
        f.Nodes.Add(new FLVER.Node { Name = "dup", ParentIndex = 2, Translation = new Vector3(0, 0.5f, 0) });
        f.Nodes.Add(new FLVER.Node { Name = "rootC", Translation = new Vector3(0, 0, 2), Scale = new Vector3(2, 0.5f, 1), FirstChildIndex = 5 });
        f.Nodes.Add(new FLVER.Node { Name = "leafC", ParentIndex = 4, Translation = new Vector3(0.25f, 0.25f, 0) });
        var m = Mesh(f, 4, new List<int> { 0, 1, 2, 2, 1, 3 }, true, Layout(f, Basic));
        int[] owner = { 1, 3, 1, 5 };
        for (int i = 0; i < 4; i++)
        {
            m.Vertices[i].BoneIndices[0] = owner[i]; m.Vertices[i].BoneIndices[1] = 0;
            m.Vertices[i].BoneWeights[0] = 1; m.Vertices[i].BoneWeights[1] = 0;
        }
        return f;
    }

    // Version 0x20010: vertex bone indices point into the mesh's palette
    static FLVER2 Palette()
    {
        var f = New(version: 0x20010);
        var m = Mesh(f, 4, new List<int> { 0, 1, 2, 2, 1, 3 }, true, Layout(f, Basic));
        m.BoneIndices.AddRange(new[] { 3, 1 });
        for (int i = 0; i < 4; i++)
        {
            m.Vertices[i].BoneIndices[0] = i % 2; m.Vertices[i].BoneIndices[1] = 0;
            m.Vertices[i].BoneWeights[0] = 1; m.Vertices[i].BoneWeights[1] = 0;
        }
        return f;
    }

    // Version 0x2001A with the same palette: vertex bone indices are node indices; the palette is not used
    static FLVER2 PaletteNew()
    {
        var f = Palette();
        f.Header.Version = 0x2001A;
        return f;
    }

    // A SpeedTree FLVER: the header's special modifier is -32768
    static FLVER2 SpeedTree()
    {
        var f = New();
        f.Header.SpecialModifier = -32768;
        Mesh(f, 3, new List<int> { 0, 1, 2 }, true, Layout(f, Basic));
        return f;
    }

    // A float32 position whose exact value has more digits than its shortest decimal (0.1f)
    static FLVER2 Precision()
    {
        var f = New();
        var m = Mesh(f, 3, new List<int> { 0, 1, 2 }, true, Layout(f, Basic));
        m.Vertices[0].Position = new Vector3(0.1f, 0.7314453125f, 1.0f / 3.0f);
        return f;
    }
}
