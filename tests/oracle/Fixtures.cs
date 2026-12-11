// The synthetic test FLVERs. They hold no game data: every value is made up here.

using System.Drawing;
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
        yield return ("vertex_data", VertexData());
        yield return ("dummies", Dummies());
        yield return ("disabled", Disabled());
        yield return ("all_disabled", AllDisabled());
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
        var v = new FLVER.Vertex(12, 3, 2);
        // Not on one line for any three consecutive vertices, so every triangle has an area
        v.Position = new Vector3(0.5f * i + 0.125f, 0.25f * (i * i % 5), -0.375f * (i % 2));
        float a = 0.4f * i;
        v.Normal = Vector3.Normalize(new Vector3(MathF.Cos(a), 0.5f, MathF.Sin(a)));
        v.NormalW = 0;
        v.UVs.Add(new Vector3(0.125f * i, 1.0f - 0.25f * i, 0));
        v.UVs.Add(new Vector3(0.5f + 0.0625f * i, 0.0625f * i, 0));
        // UV sets 2 to 11: different per vertex and per set
        for (int s = 2; s < 12; s++)
            v.UVs.Add(new Vector3(0.0625f * s + 0.03125f * i, 0.5f - 0.046875f * s + 0.015625f * i, 0));
        // Tangent sets 0 to 2: unit XYZ, different per vertex and per set; W alternates +1 and -1
        for (int s = 0; s < 3; s++)
        {
            float b = a + 1.1f * s;
            var t = Vector3.Normalize(new Vector3(-MathF.Sin(b), 0.3f * s - 0.2f, MathF.Cos(b)));
            v.Tangents.Add(new Vector4(t, (i + s) % 2 == 0 ? 1 : -1));
        }
        // Different per vertex; W alternates -1 and +1
        v.Bitangent = new Vector4(Vector3.Normalize(new Vector3(MathF.Sin(a), 0.4f, -MathF.Cos(a))), i % 2 == 0 ? -1 : 1);
        // Colour sets 0 and 1, in steps of 1/255 so the byte types keep them exactly; R, G, B and A all differ
        for (int s = 0; s < 2; s++)
            v.Colors.Add(new FLVER.VertexColor((byte)(255 - 17 * i), (byte)(16 * i + 40 * s), (byte)(200 - 9 * i),
                                               (byte)(30 + 13 * i + 50 * s)));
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
        // A dummy whose colour bytes all differ: version 0x20010 stores them B, G, R, A, later versions A, R, G, B
        f.Dummies.Add(new FLVER.Dummy { Position = new Vector3(0.1f, 0.2f, 0.3f), Forward = new Vector3(0, 0, 1),
                                        Upward = new Vector3(0, 1, 0), ReferenceID = 5, ParentBoneIndex = 0,
                                        AttachBoneIndex = 1, UseUpwardVector = true,
                                        Color = Color.FromArgb(40, 10, 20, 30) });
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

    // Normals, tangents, colours and UV sets: a skinned mesh with 3 tangent sets, 2 colour sets and 10 UV sets
    // (more than Blender's 8 UV maps), and a static mesh whose vertices sit in rotated, scaled and mirrored nodes
    static FLVER2 VertexData()
    {
        var f = New(nodes: 0);
        f.Nodes.Add(new FLVER.Node { Name = "root", Translation = new Vector3(0, 1, 0), Rotation = new Vector3(0.3f, 0.2f, 0.1f) });
        f.Nodes.Add(new FLVER.Node { Name = "child", ParentIndex = 0, Translation = new Vector3(0.5f, 0, 0),
                                     Rotation = new Vector3(0, 0.7f, 0), Scale = new Vector3(2, 2, 2) });
        f.Nodes.Add(new FLVER.Node { Name = "mirrored", Translation = new Vector3(0, 0, 1), Scale = new Vector3(-1, 1, 1) });
        f.Nodes[0].FirstChildIndex = 1;
        int skinned = Layout(f, (LT.Float3, LS.Position), (LT.UByte4, LS.Normal),
                             (LT.UByte4, LS.Tangent), (LT.UByte4, LS.Tangent), (LT.UByte4, LS.Tangent),
                             (LT.UByte4Norm, LS.VertexColor), (LT.UByte4Norm, LS.VertexColor),
                             (LT.Float4, LS.UV), (LT.Short4, LS.UV), (LT.Short4, LS.UV), (LT.Short4, LS.UV), (LT.Short4, LS.UV),
                             (LT.UByte4, LS.BoneIndices), (LT.UByte4Norm, LS.BoneWeights));
        Mesh(f, 6, new List<int> { 0, 1, 2, 3, 4, 5, 2, 1, 4 }, true, skinned);
        int rigid = Layout(f, (LT.Float3, LS.Position), (LT.UByte4, LS.Normal), (LT.UByte4, LS.Tangent),
                           (LT.UByte4Norm, LS.VertexColor), (LT.Short2, LS.UV),
                           (LT.UByte4, LS.BoneIndices), (LT.UByte4Norm, LS.BoneWeights));
        var m = Mesh(f, 9, new List<int> { 0, 1, 2, 3, 4, 5, 6, 7, 8 }, false, rigid);
        for (int i = 0; i < 9; i++) { m.Vertices[i].NormalW = i / 3; m.Vertices[i].BoneWeights[0] = 0; m.Vertices[i].BoneWeights[1] = 0; }
        return f;
    }

    // Dummies and node values: rotated, scaled, flagged and sheared nodes; dummies whose parent is moved or at the
    // origin, with and without an attach node, repeated reference IDs, a degenerate one; a mesh with a Bitangent
    static FLVER2 Dummies()
    {
        var f = New(nodes: 0);
        // Header values that differ from each other and from zero
        f.Header.BoundingBoxMin = new Vector3(-1.5f, -0.25f, -2);
        f.Header.BoundingBoxMax = new Vector3(1.5f, 2.75f, 0.5f);
        f.Header.Unk4A = true;
        f.Header.Unk4C = 6;
        f.Header.Unk5C = 3;
        f.Header.Unk5D = 2;
        f.Header.Unk68 = 4;
        var flags = new[] { 8, 10, 12, 8, 1, 8 };
        f.Nodes.Add(new FLVER.Node { Name = "root", Translation = new Vector3(0, 1, 0), Rotation = new Vector3(0.3f, 0.2f, 0.1f),
                                     FirstChildIndex = 1 });
        f.Nodes.Add(new FLVER.Node { Name = "scaled", ParentIndex = 0, Translation = new Vector3(0.5f, 0, 0),
                                     Rotation = new Vector3(0, 0.7f, 0), Scale = new Vector3(2, 1, 1), FirstChildIndex = 2 });
        // A rotated child of a node with non-uniform scale: its world axes are not at right angles (sheared)
        f.Nodes.Add(new FLVER.Node { Name = "sheared", ParentIndex = 1, Translation = new Vector3(0, 0.25f, 0),
                                     Rotation = new Vector3(0, 0, 0.6f) });
        f.Nodes.Add(new FLVER.Node { Name = "tip", ParentIndex = 2, Translation = new Vector3(0.125f, 0, 0) });
        // Switched off, unparented, at the origin
        f.Nodes.Add(new FLVER.Node { Name = "off" });
        // Scaled to nothing (vanilla ER has 388 such nodes): no rotation gives its axes
        f.Nodes.Add(new FLVER.Node { Name = "collapsed", ParentIndex = 0, Translation = new Vector3(0, 0.5f, 0),
                                     Scale = new Vector3(0, 0, 0) });
        f.Nodes[1].NextSiblingIndex = -1; f.Nodes[2].PreviousSiblingIndex = -1;
        for (int i = 0; i < flags.Length; i++)
        {
            f.Nodes[i].Flags = (FLVER.Node.NodeFlags)flags[i];
            f.Nodes[i].BoundingBoxMin = new Vector3(-0.1f * i, -0.2f, -0.3f);
            f.Nodes[i].BoundingBoxMax = new Vector3(0.1f * i, 0.2f, 0.3f);
        }
        FLVER.Dummy D(int refId, int parent, int attach, Vector3 position, Vector3 forward, Vector3 upward) =>
            new FLVER.Dummy { ReferenceID = (short)refId, ParentBoneIndex = (short)parent, AttachBoneIndex = (short)attach,
                              Position = position, Forward = forward, Upward = upward, UseUpwardVector = true };
        var dummies = new[]
        {
            D(100, 1, 3, new Vector3(0.1f, 0.2f, 0.3f), new Vector3(0, 0, 1), new Vector3(0, 1, 0)),
            D(100, 0, -1, new Vector3(-0.2f, 0.1f, 0), new Vector3(1, 0, 0), new Vector3(0, 1, 0.2f)),
            D(220, 2, 1, new Vector3(0, 0.05f, 0.1f), new Vector3(0.3f, 0.4f, 0.5f), new Vector3(0, 1, 0)),
            // Degenerate: forward parallel to upward
            D(300, 0, 0, new Vector3(0, 0, 0.2f), new Vector3(0, 1, 0), new Vector3(0, 2, 0)),
            // Its parent sits at the origin
            D(-12, 4, 2, new Vector3(0.3f, 0, 0), new Vector3(0, 0, -1), new Vector3(1, 1, 0)),
        };
        dummies[0].Color = Color.FromArgb(40, 10, 20, 30);
        dummies[0].Flag1 = true;
        dummies[0].Unk30 = 7;
        dummies[0].Unk34 = 9;
        f.Dummies.AddRange(dummies);
        var withBitangent = new List<(LT, LS)>(Basic) { (LT.UByte4, LS.Bitangent) };
        Mesh(f, 4, new List<int> { 0, 1, 2, 2, 1, 3 }, true, Layout(f, withBitangent.ToArray()));
        return f;
    }

    // Disabled nodes (flag 1): one unused, and one a mesh is weighted to, whose Disabled parent it needs
    static FLVER2 Disabled()
    {
        var f = New(nodes: 0);
        f.Nodes.Add(new FLVER.Node { Name = "root", Translation = new Vector3(0, 1, 0), FirstChildIndex = 1 });
        f.Nodes.Add(new FLVER.Node { Name = "child", ParentIndex = 0, Translation = new Vector3(0.5f, 0, 0) });
        f.Nodes.Add(new FLVER.Node { Name = "spare", Translation = new Vector3(0, 0, 1),
                                     Flags = FLVER.Node.NodeFlags.Disabled });
        f.Nodes.Add(new FLVER.Node { Name = "used_parent", Translation = new Vector3(1, 0, 0), FirstChildIndex = 4,
                                     Flags = FLVER.Node.NodeFlags.Disabled });
        f.Nodes.Add(new FLVER.Node { Name = "used", ParentIndex = 3, Translation = new Vector3(0, 0.25f, 0),
                                     Flags = FLVER.Node.NodeFlags.Disabled });
        var m = Mesh(f, 4, new List<int> { 0, 1, 2, 2, 1, 3 }, true, Layout(f, Basic));
        int[] owner = { 1, 4, 1, 4 };
        for (int i = 0; i < 4; i++)
        {
            m.Vertices[i].BoneIndices[0] = owner[i]; m.Vertices[i].BoneIndices[1] = 0;
            m.Vertices[i].BoneWeights[0] = 1; m.Vertices[i].BoneWeights[1] = 0;
        }
        return f;
    }

    // Only Disabled nodes, with no meshes and no dummies (as in some vanilla files)
    static FLVER2 AllDisabled()
    {
        var f = New(nodes: 0);
        f.Nodes.Add(new FLVER.Node { Name = "a", Flags = FLVER.Node.NodeFlags.Disabled });
        f.Nodes.Add(new FLVER.Node { Name = "b", Translation = new Vector3(0, 1, 0),
                                     Flags = FLVER.Node.NodeFlags.Disabled });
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
