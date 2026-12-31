"""Pytest path form for the corpus package's tests.

This conftest stands at the package root: pytest's package walk
places the repository root on sys.path to import it, and the
test modules under corpus/tests then import the corpus package
directly. No test module derives the root itself.
"""
