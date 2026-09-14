"""LE DOUBLE STRICT DE `fsync` — trois pannes, jamais une réussite muette.

§2quinquies.5.2 distingue trois cas, et un double qui rendrait un `fsync`
silencieusement réussi là où le test demande qu'il lève serait la
permissivité que ce dépôt a déjà payée deux fois.

  LEVE     — l'appel lève, il rend la main
  SUSPEND  — l'appel ne rend JAMAIS la main (ici : une attente bornée que
             le test interrompt, parce qu'un test qui ne finit pas n'est
             pas un test)
  PASSE    — l'appel réussit
"""
from __future__ import annotations

import time

LEVE, SUSPEND, PASSE = "lève", "suspend", "passe"


class FsyncDouble:
    """Un `fsync` dont le comportement est DÉCLARÉ, jamais deviné."""

    def __init__(self, comportement, *, attente=0.2):
        if comportement not in (LEVE, SUSPEND, PASSE):
            raise AssertionError(
                f"comportement {comportement!r} non déclaré — le double ne "
                f"devine pas ce qu'un `fsync` doit faire")
        self.comportement = comportement
        self.attente = attente
        self.appels = 0

    def __call__(self, *_a, **_k):
        self.appels += 1
        if self.comportement == LEVE:
            raise OSError("fsync a levé")
        if self.comportement == SUSPEND:
            time.sleep(self.attente)
            raise TimeoutError("fsync ne rend pas la main")
        return None
