"""Generate the one-piece GRIGRI keychain and both A1 projects."""

from design.core.viewer import ROOT

OUTPUT = ROOT / "build/grigri/v3"


if __name__ == "__main__":
    from .printing import keychain

    OUTPUT.mkdir(parents=True, exist_ok=True)
    keychain(OUTPUT)
