"""The two Bell projectors a source-replacement certificate of BB84 can declare.

Written out entry by entry, ``A`` first, so that a test of the honest models
compares them with a state no model computed.
"""

from fractions import Fraction

from certiqs_key.foundations.exact import Matrix, matrix

__all__ = ["PHI_MINUS", "PHI_PLUS"]

_H = Fraction(1, 2)

#: ``|Phi^+><Phi^+|`` with ``|Phi^+> = (|00> + |11>)/sqrt2``.
PHI_PLUS: Matrix = matrix(((_H, 0, 0, _H), (0, 0, 0, 0), (0, 0, 0, 0), (_H, 0, 0, _H)))

#: ``|Phi^-><Phi^-|`` with ``|Phi^-> = (|00> - |11>)/sqrt2``.
PHI_MINUS: Matrix = matrix(
    ((_H, 0, 0, -_H), (0, 0, 0, 0), (0, 0, 0, 0), (-_H, 0, 0, _H))
)
