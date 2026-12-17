"""Paper referee for D4.1. This never starts UE or sends network traffic."""
from dataclasses import dataclass
from itertools import product, permutations
import unittest


@dataclass(frozen=True)
class Frame:
    live: bool = True
    alive_pair: bool = True
    same_team: bool = True
    grounded_runner: bool = True
    clear_pack: bool = True
    valid_aim: bool = True
    behind: bool = True
    can_shoot: bool = True
    consenting_pair: bool = True
    connected_pair: bool = True
    meters: float = 5

    def valid(self):
        return 2 <= self.meters <= 12 and all(
            v for k, v in vars(self).items() if k != 'meters'
        )


class Invite:
    """One runner, one current request. Times in ms since server acceptance."""
    def __init__(self, serial, rounds=30):
        self.serial = serial
        self.mag = {'s1': rounds, 's2': rounds}
        self.bound = None
        self.open = True
        self.launches = 0

    def receive(self, event, at, serial=1, sender='runner', frame=Frame(), moving=True):
        if serial != self.serial or not self.open:
            return 'ignored'
        if at >= 2000:
            self.open = False
            return 'expired'
        if event == 'offer':
            if self.bound or sender not in self.mag or self.mag[sender] < 15 or not frame.valid():
                return 'ignored'
            self.bound = sender
            return 'ready'
        if sender not in ('runner', self.bound):
            return 'ignored'
        if event == 'cancel':
            self.open = False
            return 'cancelled'
        if event != 'jump' or sender != 'runner':
            return 'ignored'
        self.open = False
        if not (moving and self.bound and frame.valid() and self.mag[self.bound] >= 15):
            return 'no boost'
        self.launches += 1
        self.mag[self.bound] -= 15
        return 'boost'


class RefereeCases(unittest.TestCase):
    def test_all_ammo_and_window_edges(self):
        for rounds, meters, ms in product(range(31), [1.99, 2, 8, 12, 12.01], [1999, 2000, 2010]):
            a = Invite(1, rounds)
            f = Frame(meters=meters)
            a.receive('offer', 100, sender='s1', frame=f)
            result = a.receive('jump', ms, frame=f)
            ok = rounds >= 15 and 2 <= meters <= 12 and ms < 2000
            self.assertEqual(result == 'boost', ok)
            self.assertEqual(a.mag['s1'], rounds - 15*ok)

    def test_revocation_at_takeoff(self):
        for key in vars(Frame()):
            bad = Frame(**{key: 30 if key == 'meters' else False})
            a = Invite(1)
            self.assertEqual(a.receive('offer', 0, sender='s2', frame=bad), 'ignored')
            a.receive('offer', 10, sender='s2')
            self.assertEqual(a.receive('jump', 55, frame=bad), 'no boost')
            self.assertEqual(a.receive('jump', 100), 'ignored')
            self.assertEqual(a.mag['s2'], 30)

    def test_only_first_confirmed_and_no_rebinding(self):
        a = Invite(1)
        a.receive('offer', 40, sender='s2')
        self.assertEqual(a.receive('offer', 50, sender='s1'), 'ignored')
        self.assertEqual(a.receive('cancel', 70, sender='s1'), 'ignored')
        self.assertEqual(a.receive('cancel', 75, sender='s2'), 'cancelled')
        self.assertEqual(a.receive('offer', 80, sender='s1'), 'ignored')
        self.assertEqual(a.receive('jump', 90), 'ignored')
        self.assertEqual(a.launches, 0)

    def test_old_number_no_direction_and_late_confirmation(self):
        a = Invite(2)
        self.assertEqual(a.receive('offer', 10, serial=1, sender='s1'), 'ignored')
        self.assertEqual(a.receive('jump', 30, serial=2), 'no boost')
        self.assertEqual(a.receive('offer', 40, serial=2, sender='s1'), 'ignored')
        b = Invite(1)
        b.receive('offer', 10, sender='s1')
        self.assertEqual(b.receive('jump', 20, moving=False), 'no boost')
        self.assertEqual(b.mag['s1'], 30)

    def test_competing_offers_cancel_and_duplicate_jump(self):
        events = [('offer','s1'),('offer','s2'),('cancel','runner'),('jump','runner'),('jump','runner')]
        for order in set(permutations(events)):
            a = Invite(1)
            for i, (event,sender) in enumerate(order):
                a.receive(event, i*110, sender=sender)
            expected = order[0][0] == 'offer' and order.index(('jump','runner')) < order.index(('cancel','runner'))
            self.assertEqual(a.launches, int(expected))
            self.assertEqual(sum(a.mag.values()), 60-15*expected)
            if expected:
                self.assertEqual(a.mag[order[0][1]], 15)


if __name__ == '__main__':
    unittest.main(verbosity=2)
