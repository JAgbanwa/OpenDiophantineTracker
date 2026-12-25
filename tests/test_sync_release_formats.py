import unittest

from scripts.sync_arxiv import SyncError, detect_resolved_entries, unique_equation_count


def classify(equations, changes, *, problem="D1", body=""):
    entries = [
        {"id": f"row-{i}", "equation": equation, "problem": problem}
        for i, equation in enumerate(equations)
    ]
    source = (
        body + "\n\\section{Changes in this document between versions}\n"
        "\\subsection{Changes between versions 12 and 13}\n" + changes
    )
    resolved, _ = detect_resolved_entries(entries, source, 12, 13)
    return [entry["equation"] for entry in resolved]


class ReleaseFormatTests(unittest.TestCase):
    def test_equivalent_entries_are_counted_once_and_checked_against_body(self):
        pairs = [
            ("y^3-y=x^4-x", "x^4-y^3-x+y=0"),
            ("y^3+y=x^4+x", "x^4-y^3+x-y=0"),
            ("x^4+xy+y^3+1=0", "x^4+y^3+xy+1=0"),
        ]
        entries = [{"equation": eq} for pair in pairs for eq in pair]
        self.assertEqual(unique_equation_count(entries), 3)
        for tracked, published in pairs:
            with self.subTest(equation=tracked):
                body = "$" + published + "$"
                changes = f"The equation {body} has been removed."
                self.assertEqual(classify([tracked], changes), [tracked])
                self.assertEqual(classify([tracked], changes, body=body), [])
        with self.assertRaises(SyncError):
            classify(["y^3-y=x^4-x"], "The equation $x^4-y^3+x-y=0$ has been solved.")

    def test_only_equation_column_of_complete_solution_tables_is_evidence(self):
        changes = r"""
We solved all two-variable equations left open in version~12.
The following table lists all their integer solutions.

\begin{tabular}{ll}
\hline Equation & Integer solutions $(x,y)$ \\
\hline \(x^2+y^2=0\) & $(0,0)$ \\
$x^2+y^2=-1$ & None \\
\end{tabular}

We solved all three-monomial equations left open in version~12.
The following table gives the complete solution sets.
\[
\begin{array}{ll}
\text{Equation} & \text{Integer solutions }(x,y,z) \\
x^2+y^2+z^2=0 & x=0,\ y=0,\ z=0 \\
x+y=z & x=m+n,\ y=-n,\ z=m
\end{array}
\]
"""
        equations = ["x^2+y^2=0", "x^2+y^2=-1", "x^2+y^2+z^2=0", "x+y=z"]
        self.assertEqual(classify(equations, changes), equations)
        with self.assertRaises(SyncError):
            classify(["x=m+n"], changes)

    def test_partial_or_negated_table_claim_is_insufficient(self):
        for claim, scope in (("We discussed", "some"), ("We have not solved all", "all their")):
            with self.subTest(claim=claim), self.assertRaises(SyncError):
                intro = f"{claim} two-variable equations. The following table lists {scope} integer solutions."
                classify(["x^2+y^2=1"], intro + r"""
\begin{tabular}{ll}
Equation & Integer solutions $(x,y)$ \\
$x^2+y^2=1$ & $(1,0)$ \\
\end{tabular}
""")

    def test_table_with_tex_spacing_and_math_columns(self):
        changes = r"""
We solved all four equations left open in version~12.\ The following
table lists all their integer solutions.
\begin{tabular}{>{$}l<{$}l}
\hline \textbf{Equation} & \textbf{Integer\ solutions} $(x,y)$ \\
\hline x^2+y^2=0 & $(0,0)$ \\
\end{tabular}
"""
        self.assertEqual(classify(["x^2+y^2=0"], changes), ["x^2+y^2=0"])

    def test_active_removal_of_displayed_pair(self):
        equations = ["x^3+y^3+z^3+t^3+s^3=0", "x^2y+y^2z+z^2t+t^2s+s^2x=0"]
        changes = rf"""
The symmetric equation \[{equations[0]}\] and the cyclic equation
\[{equations[1]}.\]
We have therefore removed both these five-variable equations from Section~3.
"""
        self.assertEqual(classify(equations, changes), equations)

    def test_signed_pair_respects_open_body(self):
        changes = r"""
We determined all integer solutions of the equations $x^3y^2=z^3\pm z+1$.
We have removed these two equations from Table~9.
"""
        equations = ["x^3y^2=z^3-z+1", "x^3y^2=z^3+z+1"]
        self.assertEqual(classify(equations, changes), equations)
        body = "$" + equations[0] + "$"
        self.assertEqual(classify(equations, changes, body=body), equations[1:])
        self.assertEqual(classify(equations, changes, body=r"$x^3y^2=z^3\pm z+1$"), [])

    def test_unrelated_or_negated_mentions_do_not_borrow_evidence(self):
        for changes in (
            "Unlike $x^2=1$, we determined all integer solutions of $z^2=4$.",
            "We determined all integer solutions of $x^2=1$. But $x^2=1$ remains open.",
            "We discuss $x^2=1$ and $z^2=4$. We have removed both references.",
            r"We have not found the integer solution \[(x,y)=(1,0)\] of $x^2=1$.",
        ):
            with self.subTest(changes=changes), self.assertRaises(SyncError):
                classify(["x^2=1"], changes, problem="P6")

    def test_new_open_table_does_not_negate_previous_removal(self):
        changes = r"""
We proved that the equation \[x^4+y^4+z^4=0\]
has no integer solutions other than $(x,y,z)=(0,0,0)$.
This solves Problem~5 for the equation, which has therefore been removed from Section~5.
Table~5 lists the new smallest equations for which Problem~5 remains open.
"""
        equations = ["x^4+y^4+z^4=0"]
        self.assertEqual(classify(equations, changes, problem="P5"), equations)

    def test_integer_witness_only_settles_integer_existence(self):
        changes = r"We found the integer solution \[(x,y,z)=(1,0,0)\] of $x^3+y^3+z^3=1$."
        equations = ["x^3+y^3+z^3=1"]
        self.assertEqual(classify(equations, changes, problem="P6"), equations)
        for problem in ("P4", "P7"):
            with self.subTest(problem=problem), self.assertRaises(SyncError):
                classify(equations, changes, problem=problem)
