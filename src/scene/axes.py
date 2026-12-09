# The one mapping from FLVER coordinates to Blender's, for every kind of data


def convert_coordinates(x, y, z, z_up):
    """Convert coordinates based on coordinate system setting."""
    if z_up:
        return (x, z, y)  # Swap Y and Z for Blender's Z-up
    else:
        return (x, y, z)  # Keep original Y-up
