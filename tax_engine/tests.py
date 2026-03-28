from datetime import date
from django.test import TestCase
from django.core.exceptions import ValidationError
from .models import TaxCategory, TaxRule
from .services import TaxCalculator

class TaxEngineTests(TestCase):
    def setUp(self):
        self.category = TaxCategory.objects.create(code='TVA', name='TVA Normale')

    def test_no_overlap(self):
        """
        Tests that non-overlapping rules can be created.
        """
        TaxRule.objects.create(
            category=self.category,
            rate=20.0,
            valid_from=date(2023, 1, 1),
            valid_until=date(2023, 12, 31)
        )
        # Next rule starts exactly after
        TaxRule.objects.create(
            category=self.category,
            rate=21.0,
            valid_from=date(2024, 1, 1)
        )
        self.assertEqual(TaxRule.objects.count(), 2)

    def test_overlap_simple(self):
        """
        Rule 2 completely inside Rule 1.
        """
        TaxRule.objects.create(
            category=self.category,
            rate=20.0,
            valid_from=date(2023, 1, 1),
            valid_until=date(2023, 12, 31)
        )

        overlap_rule = TaxRule(
            category=self.category,
            rate=25.0,
            valid_from=date(2023, 6, 1),
            valid_until=date(2023, 6, 30)
        )
        with self.assertRaisesMessage(ValidationError, "Date overlap detected"):
            overlap_rule.save()

    def test_overlap_infinity(self):
        """
        Rule 1 has no end date, Rule 2 starts after Rule 1's start.
        """
        TaxRule.objects.create(
            category=self.category,
            rate=20.0,
            valid_from=date(2023, 1, 1)
        )

        overlap_rule = TaxRule(
            category=self.category,
            rate=25.0,
            valid_from=date(2023, 2, 1)
        )
        with self.assertRaisesMessage(ValidationError, "Date overlap detected"):
            overlap_rule.save()

    def test_calculation_percentage(self):
        TaxRule.objects.create(
            category=self.category,
            rate=20.0,
            valid_from=date(2023, 1, 1)
        )
        
        amount = 100
        tax = TaxCalculator.calculate_tax(amount, 'TVA', date(2023, 5, 1))
        self.assertEqual(tax, 20.0)

    def test_calculation_fixed(self):
        fixed_cat = TaxCategory.objects.create(code='STAMP', name='Duty Stamp')
        TaxRule.objects.create(
            category=fixed_cat,
            rate=5.0,
            is_fixed_amount=True,
            valid_from=date(2023, 1, 1)
        )
        
        tax = TaxCalculator.calculate_tax(100, 'STAMP', date(2023, 5, 1))
        self.assertEqual(tax, 5.0)

    def test_rule_lookup_not_found(self):
        with self.assertRaises(ValueError):
            TaxCalculator.calculate_tax(100, 'NONEXISTENT', date(2023, 5, 1))
