# Decides which FLVER nodes become bones when Disabled nodes are skipped

# Bit 1 of a node's flags: the node is Disabled (SoulsFormats' FLVER.Node.NodeFlags.Disabled)
DISABLED = 1


def kept_nodes(nodes, bindings, follow_nodes):
    """
    The nodes that get a bone when Skip Disabled Bones is on.

    Every node not marked Disabled is kept. A Disabled node is kept too when it is used (a mesh's
    vertex follows it, or a dummy follows it), and every parent of a kept node is kept, so a used
    node keeps its place in the hierarchy. A parent outside the list, or a loop of parents, ends the
    walk, as in :func:`armature.node_world_matrices`.

    Parameters
    ----------
    nodes : list of Bone
        The FLVER's nodes.
    bindings : iterable of list of list of tuple
        Per mesh, per vertex, ``(node index, weight)`` pairs, as :func:`mesh.vertex_bindings` gives them.
    follow_nodes : iterable of int
        The nodes the imported dummies follow.

    Returns
    -------
    tuple of (list of int, int)
        The kept node indices in node order, and how many of them are Disabled.
    """
    count = len(nodes)
    used = {node for mesh in bindings for vertex in mesh for node, _ in vertex}
    used.update(follow_nodes)
    kept = {i for i, node in enumerate(nodes) if not node.unk3C & DISABLED}
    kept.update(i for i in used if 0 <= i < count)
    for start in list(kept):
        parent, steps = nodes[start].parent_index, 0
        while 0 <= parent < count and steps < count and parent not in kept:
            kept.add(parent)
            parent, steps = nodes[parent].parent_index, steps + 1
    disabled = sum(1 for i in kept if nodes[i].unk3C & DISABLED)
    return sorted(kept), disabled
