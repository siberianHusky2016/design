"""Run the same fit and motion tests for every active configuration."""

from . import family, grip, head, motion, plates, trigger


def validate(cam, *, quick=False):
    if not __debug__:
        raise RuntimeError("Geometry checks require assertions. Run Python without -O.")
    family.parts(cam)
    head.check(cam.spec)
    plates.check(cam)
    grip.check(cam)
    trigger.check(cam)
    motion.check(cam, positions=3 if quick else 125)
