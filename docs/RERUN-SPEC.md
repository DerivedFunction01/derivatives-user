# Rerun spec: mechanism requirements for the rebuilt apparatus

The governing record for the classifier rerun. The apparatus
is rebuilt from an empty tree; the two mechanism requirements
below are part of its first form, not corrections applied to a
standing one. Each requirement is stated as the behavior the
rebuilt apparatus carries, with the defect form it excludes.

## 1. Quantitative cues are decision inputs

The apparatus counts strict quantitative cues per sentence
span: a positive set (quantity-bearing phrases, of the
notional and fair-value kind) and a negative set (hypothetical
and non-use phrases, of the would-not-have and do-not-use
kind). The aggregates are decision inputs. The decision path
consumes them when it decides a cell: a span whose positive
cues stand unanswered weighs differently from a span whose
positive cues are answered by negative cues in the same span,
and the decision carries the counts it consumed as part of
its evidence.

A cue aggregate computed after the decision, attached to the
decision record as metadata and read by no decision, is a
defect form: the apparatus either decides with the axis or
does not compute it.

## 2. A negation binds at its declared scope

A negation carries a scope, and its condition is evaluated at
that scope. For sentence scope, the negation's whole
condition, every leg and the or-series group together, must
hold inside the one sentence the negation vetoes; a condition
whose parts hold in different sentences vetoes none of them.
Section scope and local-window scope evaluate as their scope
states: the section that carries the condition, the token
window the record declares.

A negation whose trigger is evaluated at document level while
its veto applies at a narrower scope is a defect form: the
breadth of the trigger and the breadth of the veto are one
question, answered at the declared scope.
