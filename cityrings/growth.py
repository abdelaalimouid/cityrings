"""Measure the growth in a circle, and notice when the data cannot be trusted.

The limits below were set by looking at the yearly figures of about 50 cities:
  Singapore   34% dated 1986 and at most 5% in the years near it: a fault
  Nairobi     7% dated 1999, after years of almost nothing: a gap filled in one go
  Ordos       23% dated 2010, but 14% and 11% in the years beside it: a real building boom
  Kinshasa    nothing dated from 1986 to 2001: a gap, so "by 1985" really means "by 2001"
"""
import numpy as np

FIRST, LAST = 1985, 2015
OLD_CITY = 0.20  # less growth than this and the poster is nearly one colour
SPARSE = 0.05  # less of the circle built up than this and the poster is nearly empty


def fitting_radius(years, widest_km):
    """The widest whole-kilometre radius at which a circle is at least a fifth built up.

    years is a square sample that reaches widest_km from its centre. Without this a city the
    size of Fes is a small blot in a large empty circle.
    """
    step = (np.arange(len(years)) + 0.5) / len(years) * 2 - 1
    distance = np.hypot(step[None, :], step[:, None]) * widest_km
    built = {km: (years[distance <= km] > 0).mean() for km in range(widest_km, 2, -1)}
    return next((km for km, part in built.items() if part >= 0.2), max(built, key=built.get))


class Growth:
    """Figures for the years inside a circle.

    region is the same for the wider area around it. A gap in the satellite record touches the
    whole region, so a year that stands out in a small town only is taken as real building.
    since is a year chosen by the reader: everything up to it counts as old.
    """

    def __init__(self, years, inside, region=None, since=None):
        counts = np.bincount(years[inside], minlength=LAST + 1)
        self.total = int(counts[FIRST:].sum())
        self.built = self.total / counts.sum()  # part of the circle that is built up
        self.shares = counts[FIRST:] / max(self.total, 1)  # part of the built-up area, by year
        self.known_from = FIRST + self._blank_years()  # dates up to here are missing
        self.old_until = max(self.known_from, since or FIRST)
        self.after = float(self.shares[self.old_until - FIRST + 1:].sum())
        self.spike = self._spike()
        if self.spike and since and self.spike[0] <= self.old_until:
            self.spike = None  # a wrong year before the chosen one changes nothing
        if self.spike and region and (not region.spike or region.spike[0] != self.spike[0]):
            self.spike = None

    def _blank_years(self):
        """How many years from 1986 on hold almost nothing (0 if fewer than three)."""
        average, blank = self.shares[1:].mean(), 0
        if self.shares[0] < 0.05:  # a new town: nothing was built because nothing was there
            return 0
        for n in range(1, len(self.shares)):
            so_far = self.shares[1:n + 1].mean()
            stock = self.shares[:n].sum()
            if max(self.shares[n], so_far) < 0.1 * average and self.shares[n] < 0.002 * stock:
                blank = n
        return blank if blank >= 3 else 0

    def _spike(self):
        """The one year that holds far more than the years around it, or None."""
        year = int(self.shares[1:].argmax()) + 1
        near = np.r_[self.shares[max(1, year - 2):year], self.shares[year + 1:year + 3]]
        share = self.shares[year]
        if share >= 0.05 and share >= 4 * self.shares[1:].mean() and share >= 2 * near.max():
            return FIRST + year, float(share)
        return None

    def headline(self, radius_km):
        """The line printed on the poster."""
        if self.spike:
            year, share = self.spike
            doubt = "the early years" if year < 1990 else f"dates up to {year}"
            return f"{share:.0%} is dated {year} alone: {doubt} are not reliable here."
        share = "Less than 1%" if 0 < self.after < 0.01 else f"{'Only ' if self.after < OLD_CITY else ''}{self.after:.0%}"
        if self.old_until > self.known_from:
            return f"{share} of the built-up area within {radius_km:g} km is newer than {self.old_until}."
        if self.known_from > FIRST:
            return f"{share} of the built-up area within {radius_km:g} km appeared after {self.old_until}. Earlier dates are missing."
        return f"{share} of the built-up area within {radius_km:g} km appeared after {FIRST}."

    def warnings(self, radius_km):
        """What the person making the poster should know."""
        if self.spike:
            year, share = self.spike
            yield (f"{share:.0%} of the built-up area is dated {year} alone, far more than the years around it. "
                   f"That is most likely a fault in the data, not a building boom. The poster says so.")
        if self.known_from > FIRST:
            yield (f"Almost nothing is dated 1986 to {self.known_from}, so the data has a gap here. "
                   f"The first colour means 'by {self.old_until}', not 'by 1985', and the legend says so.")
        if self.after < OLD_CITY:
            yield (f"Only {self.after:.0%} is later than {self.old_until}, so most of the poster has one colour. "
                   f"The data cannot show how the older parts grew.")
        if self.built < SPARSE:
            yield (f"Only {self.built:.1%} of the circle is built up, so the poster looks empty. "
                   f"Try a smaller circle, such as --radius {max(2, round(radius_km / 3))}.")
