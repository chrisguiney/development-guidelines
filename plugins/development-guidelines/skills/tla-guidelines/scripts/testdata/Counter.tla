---------------------------- MODULE Counter ----------------------------
(* A counter that climbs to Max and stays there. Fixture for check-configs
   and tla-outline: Small always holds; Tiny, Even and Overshoots do not. *)
EXTENDS Naturals

CONSTANT Max

VARIABLE x

vars == <<x>>

Init == x = 0

Up == x < Max /\ x' = x + 1

Stay == x = Max /\ UNCHANGED x

Next == Up \/ Stay

Spec == Init /\ [][Next]_vars

-----------------------------------------------------------------------------

Small == x <= Max

Tiny == x <= 1

Even == x % 2 = 0

Overshoots == <>(x > Max)

=============================================================================
