# The error the reader raises for a file it understands but cannot import; plain Python


class FlverError(Exception):
    """
    A FLVER file that cannot be imported, with a message to show the user.

    Parameters
    ----------
    template : str
        A template from :mod:`messages`, translated when shown.
    **fields
        The template's named fields.
    """

    def __init__(self, template: str, **fields):
        super().__init__(template.format(**fields))
        self.template = template
        self.fields = fields
