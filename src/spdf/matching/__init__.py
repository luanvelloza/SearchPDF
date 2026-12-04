"""Tester filter of the pipeline: page text + target -> Match."""

from spdf.matching.fuzzy import FuzzyMatcher, build_fuzzy_matcher
from spdf.matching.matchers import Matcher, build_matcher

__all__ = ["FuzzyMatcher", "Matcher", "build_fuzzy_matcher", "build_matcher"]
