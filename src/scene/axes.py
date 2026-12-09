# The one mapping from FLVER coordinates to Blender's, for every kind of data
#
# FLVER space is left-handed with +Y up; Blender's is right-handed. Both options mirror one axis,
# which turns the game's winding into Blender's with the triangle index order kept:
# - Z-up swaps Y and Z: up is +Z and the model faces -Y, Blender's own front;
# - Y-up negates Z: up is +Y and the model faces +Z, as in glTF.


def convert_coordinates(x, y, z, z_up):
    """
    A FLVER point or direction in Blender's space.

    Parameters
    ----------
    x, y, z : float
        The coordinates in FLVER space.
    z_up : bool
        True for the Z-up option, False for Y-up.

    Returns
    -------
    tuple of float
        ``(x, z, y)`` for Z-up, ``(x, y, -z)`` for Y-up.
    """
    if z_up:
        return (x, z, y)
    return (x, y, -z)
