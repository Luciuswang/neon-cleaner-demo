"""Rest the front collar and the overlying plait together. Units are cm."""


def smooth(t):
    t=max(0.,min(1.,t))
    return t*t*(3-2*t)


def drop(y,z):
    # No change at the shoulder seam or behind the nape. A smooth transition
    # leaves the braid anchored and the EL piping continuous at both lapels.
    return 2.7*smooth((6.5-y)/14.)*smooth((z-135.5)/9.1)
