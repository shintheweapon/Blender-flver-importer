# Changelog

All notable changes to this project will be documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.4.0] (2026-12-11)

### Added
- A **Skip Disabled Bones** option (on by default): no bones for the nodes the file marks Disabled (node flag 1),
  unless a mesh is weighted to them or an imported dummy follows them; those are kept with their parents, and the
  console names the file and how many it kept. A file of only Disabled nodes and no meshes or dummies gets no armature

### Changed
- By default the armature holds only the nodes not marked Disabled, as 0.2.0 mostly did (Elden Ring parts: 16 bones
  instead of 124, the median over the vanilla files). Untick Skip Disabled Bones for a bone per node, as in 0.3.0

## [0.3.0] (2026-12-10)

### Added
- Each imported mesh object has a `flver_mesh_index` custom property: the index of its mesh in the FLVER file
- Each bone has a `flver_node_index` custom property: the index of its node in the FLVER file (Blender keeps its own
  bone order)
- The file's vertex normals become custom normals, with a **Custom Normals** option (on by default; off, Blender
  computes smooth normals from the faces). A static mesh's normals are turned with its node, as its positions are
- Every UV set is imported: sets 0 to 7 become UV maps, and sets 8 and up (counted from 0; some Elden Ring meshes
  have up to 12) become point attributes `flver_uv_8`, `flver_uv_9` and so on, because Blender keeps at most 8 UV
  maps. All hold the same (u, 1 - v) as the UV maps
- Each vertex colour set becomes a colour attribute (`Color`, `Color.001` ...) with the values as read; the first is
  the active and the render colour
- Each tangent set becomes two point attributes: `flver_tangent` (the direction, in Blender's space) and
  `flver_tangent_w` (W as read); further sets are `flver_tangent_1`, `flver_tangent_1_w` and so on
- The normal W of each vertex becomes the integer point attribute `flver_normal_w`
- Dummies become arrow empties named `Dummy_<reference ID>`, placed in their parent node's space and turned by their
  forward and upward vectors, with the options **Import Dummies** and **Parent to Attach Bone** (both on)
- A **Bone Orientation** option: **Tidy** (as before, the default) or **Game** (each bone takes its node's own axes,
  as Armature2JSON exports them; Connect Child Bones is not used)
- The file's own values are kept as custom properties on bones, mesh objects, the model's collection (the header) and
  dummies, and the vertex Bitangent field as the attributes `flver_bitangent` and `flver_bitangent_w`

### Fixed
- Meshes made only of degenerate triangles (a vertex repeated, as some mods use to hide a mesh) crashed Blender; such
  triangles are now dropped, and a mesh left with none is skipped with a line in the console
- The main face set of each mesh is the one with no flags; LOD and motion-blur copies, including LodLevelEx ones, no
  longer take its place or stop the import
- Triangle strips restart at index 0xFFFF, as in the game files
- A mesh whose position is stored in more than one vertex buffer no longer gets each vertex twice (half of them loose)
- Each UV member of a mesh is its own UV set
- Vertex members decode as SoulsFormats reads them: Half2 and Half4 UVs (packed integers, not half floats), Color,
  UByte4 and Byte4 UVs, UShort2 bone indices, Color and Short4 bone weights, and Float4 positions were read wrongly
- Half2 and Half4 members had the wrong size, which put any member after them at the wrong place
- Packed UVs use the larger scale from FLVER version 0x2000E, as SoulsFormats does (was 0x2000F)
- Every node becomes a bone: bones were placed by walking child and sibling links from the first node, which most
  files do not link that way, and the bones it missed were left without length and deleted by Blender
- Node scale is applied to bone positions
- Weights of nodes with the same name land on the right bone
- Static meshes (FLVER Dynamic = 0, such as rigid weapon and armour parts) are placed where the game draws them: each
  vertex is moved by the world matrix of the node its normal W names, and follows that node fully (its first bone index
  when W is out of range); they were left at their node-local positions and unbound
- A skinned vertex whose bone weights are all zero follows its normal W node fully (its first bone index when W is
  out of range), as Aqua's converter does, instead of following no bone
- In FLVER version 0x20010 and older, vertex bone indices go through the mesh's own bone list; newer versions keep
  using them as node indices (see Known limits in the README)
- A mesh's bone list is read with its stored count (an empty count no longer reads unrelated data)
- No bone is left without length (Blender deletes such bones), also when Connect Child Bones meets a child on its
  parent's position
- A FLVER file that is cut short no longer hangs Blender; it is reported as ending early, also when it ends inside its
  vertex data (that gave an assertion or struct error)
- When one of several chosen files fails to import, the failure is reported with the file's name and the other files
  still import
- An import called from a script with only `filepath` set imports that file
- A SpeedTree FLVER is refused with a message naming the file, instead of an error trace
- Dummy reference IDs, Unk30 and Unk34 are read signed, as SoulsFormats reads them
- Simplified Chinese UI: the Coordinate System option shows the add-on's 坐标系 instead of Blender's own 坐标系统

### Changed
- The Y-up option is now **Y-up (Z mirrored)**: it keeps Y up and negates Z, so the model is the right way round and
  its faces point outwards (as in glTF, facing +Z). Before, it kept the file's coordinates unchanged, which in Blender
  gave a mirror image with its faces pointing inwards
- Maintainer is now shintheweapon
- UV maps are named `UVMap`, `UVMap.001` ... in set order; the one UV map was named `Float2`
- A mesh without UV sets gets no UV map; it got one filled with (0, 1)
- The source moved into `src/`, with a build script (`build.ps1`) and a test suite (`tests/`)
- The release zip is named `io_import_flver-<version>.zip` (was `io_import_flver_vX.X.X.zip`)
- Vertex data is decoded with numpy, which Blender bundles: one array step per vertex member instead of one Python
  step per vertex. The decoded values are the same

## [0.2.0] - 2026-03-19

### Added
- Blender 4.2 extension system support (`blender_manifest.toml`, drops `bl_info`)
- Connect Child Bones import option (enabled by default)
- Simplified Chinese (简体中文) UI translation

### Fixed
- Bone orientation now uses a geometric approach instead of rotation-matrix accumulation,
  fixing bones pointing in incorrect directions after import

## [0.1.1] - 2026-02-02

### Fixed
- Handle `EDGE_COMPRESSED` vertex data type in vertex buffer parsing

## [0.1.0] - 2026-02-01

### Added
- Initial release
- Import meshes and armatures from FLVER files
- Support for Bloodborne, Dark Souls 3, Elden Ring, and Elden Ring Nightreign
- Coordinate system selection (Z-up Blender / Y-up Native)
- No external tool dependencies
