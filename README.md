# FLVER Importer for Blender 4.2+

A Blender addon for importing FLVER model files from FromSoftware games. This is an updated and streamlined version of the original [FromSoftware-Blender-Importer](https://github.com/FelixBenter/FromSoftware-Blender-Importer).

## Features

- Direct `.flver` file import
- Blender 4.2+ extension (uses `blender_manifest.toml`, no legacy `bl_info`)
- Armature/rig import with bone weights
- **Skip Disabled Bones** (on by default): no bones for the nodes the file marks Disabled, which parts keep but don't
  use, unless a mesh or dummy uses them; off, every node becomes a bone
- The file's vertex normals as custom normals
- Every UV set (UV maps `UVMap`, `UVMap.001` ...; sets past Blender's 8 UV maps as `flver_uv_8` and up)
- Vertex colours as colour attributes (`Color`, `Color.001` ...)
- The file's tangents and normal W kept as point attributes: `flver_tangent` (direction) and `flver_tangent_w` per
  tangent set (`flver_tangent_1`, `flver_tangent_1_w` and so on for further sets), and `flver_normal_w`
- Dummies (the file's marker points for hits, effects and attachments) as arrow empties named `Dummy_<reference ID>`,
  each following its attach bone (or its parent bone)
- Bone Orientation: **Tidy** (bones point at their children) or **Game** (each bone takes its node's own axes, as
  [Armature2JSON](https://github.com/shintheweapon/blender_armature2json) exports them)
- The file's own values kept as custom properties, as the file stores them (FLVER space, no axis change):
  - on each bone: `flver_node_flags`, `flver_translation`, `flver_rotation` (Euler XZY, radians), `flver_scale`,
    `flver_bounding_box_min`, `flver_bounding_box_max`, `flver_parent_index`, `flver_child_index`,
    `flver_next_sibling_index`, `flver_previous_sibling_index`;
  - on each mesh object: `flver_dynamic`, `flver_mesh_node_index`, `flver_bone_indices`, `flver_mesh_material_index`,
    `flver_material_name`, `flver_mtd_path`, `flver_material_index`, `flver_face_set_flags` (hex text),
    `flver_vertex_layouts`;
  - on the model's collection, the file header: `flver_version`, `flver_big_endian`, `flver_unicode`,
    `flver_bounding_box_min`, `flver_bounding_box_max`, `flver_unk4a`, `flver_unk4c`, `flver_unk5c`, `flver_unk5d`,
    `flver_unk68`, `flver_default_vertex_index_size`;
  - on each dummy: `flver_dummy_index` and every field of the dummy;
  - the vertex Bitangent field as the point attributes `flver_bitangent` and `flver_bitangent_w`
- Coordinate system selection (Z-up Blender / Y-up with Z mirrored)
- Connect Child Bones option for cleaner armature display
- Simplified Chinese (简体中文) UI translation
- Support for newer games including Elden Ring Nightreign
- No external tool dependencies

## Tested Games

- Bloodborne
- Dark Souls 3
- Elden Ring
- Elden Ring Nightreign

## Installation

1. Download the `io_import_flver-<version>.zip` file from Releases (releases up to 0.2.0 are named
   `io_import_flver_vX.X.X.zip`), or build it (see [Build](#build))
2. In Blender, go to **Edit > Preferences > Add-ons**
3. Click the **drop-down arrow** (top-right) and select **"Install from Disk..."**
4. Select the downloaded zip
5. Enable the addon by checking the checkbox

> You can also drag and drop the zip file directly onto the Blender window.

## Usage

1. Go to **File > Import > FromSoftware FLVER (.flver)**
2. Select the coordinate system:
   - **Z-up (Blender)** - Converts to Blender's coordinate system
   - **Y-up (Z mirrored)** - Keeps Y up and negates Z, so the model is the right way round (as in glTF, facing +Z)
3. Select the **Bone Orientation**:
   - **Tidy** (default) - each bone points at its children, a leaf follows its parent, and rolls face up
   - **Game** - each bone takes its node's own axes, as Armature2JSON exports them (Connect Child Bones is not used)
4. Optionally toggle **Skip Disabled Bones** (enabled by default): makes no bones for the nodes the file marks
   Disabled, unless a mesh is weighted to them or a dummy follows them (the console then names the file and how many
   it kept); off, every node becomes a bone
5. Optionally toggle **Connect Child Bones**: connects single-child bones to their parent for a cleaner rig display (enabled by default; branching bones are unaffected; Tidy only)
6. Optionally toggle **Custom Normals**: uses the file's vertex normals (enabled by default); off, Blender computes
   smooth normals from the faces
7. Optionally toggle **Import Dummies** (enabled by default) and **Parent to Attach Bone**: each dummy follows its
   attach bone (enabled by default); off, its parent bone
8. Select one or multiple `.flver` files to import

## Removed Features

This addon has been streamlined from the original. The following features have been removed:

- **DCX unpacking** - Use [WitchyBND](https://github.com/ividyon/WitchyBND) by Ividyon to unpack `.dcx`
  archives before importing
- **Texture import** - Textures are not imported; this addon focuses on mesh and rig only
- **Yabber dependency** - No longer required
- **texconv.exe dependency** - No longer required

## Known limits

- **FLVER version 0x20010 and older (Dark Souls 2 and earlier):** a mesh's vertex bone indices are read as pointing
  into the mesh's own bone list, as other FromSoftware tools read them. This has been tested on made-up files only.
- **SpeedTree models** and **edge-compressed vertex data** (PlayStation 3 files) are not read.
- **UV sets past 8:** Blender keeps at most 8 UV maps on a mesh, so UV sets 8 and up (counted from 0) become point
  attributes `flver_uv_8`, `flver_uv_9` and so on, holding the same (u, 1 - v) as the UV maps.
- **Custom normals** are stored by Blender in a packed form: most come back within 0.014 of the file's normals, but
  about 1 corner in 10,000 comes back further off (measured on Elden Ring, Bloodborne and mod files).
- **Game bone orientation:**
  - Blender keeps a bone as a head, a tail and a roll, so a bone pointing almost straight along -Y comes back very
    slightly turned: up to 0.0006 in its axes (about 0.03 degrees), measured on Elden Ring files.
  - A node whose world axes are not at right angles (a rotation under a non-uniform scale, for example some cloth
    nodes) has no exact bone; its X axis is kept exactly.
  - A node scaled to nothing has no axes; its bone takes the armature's own.
- **Dummy positions** are read in their parent node's space, as Elden Ring files hold them. Some mod files seem to hold
  world positions instead; those dummies are placed as if they did not.

## Develop

The add-on's files are in `src/`:
- `importer.py`: imports one file: reads it, then builds the collection, armature and meshes;
- `flver/`: reading the file, no Blender objects:
  - `model.py`: the data classes;
  - `reader.py`: the binary structure;
  - `decode.py`: vertex data and triangles per mesh;
- `scene/`: the Blender objects:
  - `axes.py`: the mapping from FLVER coordinates to Blender's;
  - `armature.py`: the armature from the FLVER nodes;
  - `mesh.py`: one mesh object per FLVER mesh;
  - `vertex_data.py`: the UV maps, colours, tangents, normal W and custom normals of a mesh;
  - `dummies.py`: one empty per dummy;
  - `raw_values.py`: the file's own values as custom properties;
- `operator.py`: the import command and its File > Import entry;
- `i18n_zh_hans.py`: the Simplified Chinese table;
- `__init__.py`: registration.

### Test

```
blender.exe -b --factory-startup -P tests\run_tests.py
```

The tests run inside Blender. They compare the add-on's import with the reading of the same file by
[SoulsFormatsNEXT](https://github.com/soulsmods/SoulsFormatsNEXT), the reference reader:
- `tests/fixtures/` holds small made-up FLVER files and that reading of each as JSON. Both are committed, so these tests
  need nothing else.
- Tests that import real game files read their paths from `tests/local_paths.json`, which git ignores, and are skipped
  without it. It holds one JSON object of role to path, for example `{"weapon": "<path to WP_A_7050.flver>"}`.
  Their readings come from `python tests/make_oracle.py local`, which writes `tests/local_oracle/` (git-ignored).

`tests/oracle/` is the reference reader's program (C#, .NET 9). `tests/make_oracle.py` builds it against a
SoulsFormatsNEXT checkout named by the `souls_formats_project` key of `tests/local_paths.json`
(`"<path to SoulsFormatsNEXT>/SoulsFormats/SoulsFormats.csproj"`). `python tests/make_oracle.py fixtures` rewrites
the fixtures. The Game round-trip test also needs Armature2JSON's `src` folder, named by the `armature2json_src` key
(`"<path to Armature2JSON>/src"`); without it, that test is skipped.

### Build

```
.\build.ps1
```

`build.ps1` builds `dist\io_import_flver-<version>.zip` with Blender's extension build and checks the zip layout.
Pass the Blender path with `-Blender "<path to blender.exe>"`, or put it on the first line of `build.local.txt`
(git-ignored).

## References

This addon is based on and takes reference from:

- [FromSoftware-Blender-Importer](https://github.com/FelixBenter/FromSoftware-Blender-Importer) - Original addon by Felix Benter
- [SoulsFormats](https://github.com/JKAnderson/SoulsFormats) - .NET library for FromSoftware formats by JKAnderson
- [SoulsFormatsNEXT](https://github.com/soulsmods/SoulsFormatsNEXT) - Community continuation of SoulsFormats by SoulsMods
- [Smithbox](https://github.com/vawser/Smithbox) - FromSoftware game editor by Vawser
- [Aqua Toolset](https://github.com/Shadowth117/Aqua-Toolset) - Model conversion tools by Shadowth117
