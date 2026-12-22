from typing import NamedTuple


class Version(NamedTuple):
    major: int
    minor: int
    patch: int

    def __str__(self):
        return "{}.{}.{}".format(self.major, self.minor, self.patch)


VERSION = Version(1, 0, 0)
