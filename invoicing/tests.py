from django.test import TestCase
from decimal import Decimal
from datetime import date
from companies.models import CompanyProfile
from tax_engine.models import TaxCategory, TaxRule
from .models import Invoice, InvoiceLine

class InvoicingCalculationTests(TestCase):
    def setUp(self):
        # 1. Company Profile
        self.company = CompanyProfile.objects.create(name="Bel'Optique", tax_id="IFU123456")
        
        # 2. Tax Category (VAT 18%)
        self.tva_std = TaxCategory.objects.create(code='TVA_STD', name='TVA Standard')
        TaxRule.objects.create(
            category=self.tva_std,
            rate=Decimal('0.18'), # 18% as 0.18 multiplier
            valid_from=date(2025, 1, 1)
        )

    def test_invoice_precision_standard_tva(self):
        """
        Vérifie qu'une facture avec plusieurs lignes (monture + verres) 
        calcule parfaitement les totaux HT, Taxe et TTC.
        """
        invoice = Invoice.objects.create(
            company=self.company,
            client_name="Client Test",
            issue_date=date(2025, 3, 27)
        )
        
        # Ligne 1: Monture (150,000 FCFA)
        InvoiceLine.objects.create(
            invoice=invoice,
            description="Monture de lunettes Ray-Ban",
            quantity=Decimal('1.0'),
            unit_price_ht=Decimal('150000.00'),
            applied_tax_category=self.tva_std
        )
        
        # Ligne 2: Verres (42,500 x 2 = 85,000 FCFA)
        InvoiceLine.objects.create(
            invoice=invoice,
            description="Verres Essilor Crizal",
            quantity=Decimal('2.0'),
            unit_price_ht=Decimal('42500.00'),
            applied_tax_category=self.tva_std
        )
        
        invoice.refresh_from_db()
        
        # Attendu:
        # HT = 150000 + 85000 = 235000
        # Tax = 235000 * 0.18 = 42300
        # TTC = 277300
        
        self.assertEqual(invoice.total_ht, Decimal('235000.0000'))
        self.assertEqual(invoice.total_tax, Decimal('42300.0000'))
        self.assertEqual(invoice.total_ttc, Decimal('277300.0000'))

    def test_progressive_tax_logic(self):
        """
        Vérifie le calcul par tranches progressives.
        Tranche 1: 0 - 500,000  @ 1% (0.01)
        Tranche 2: 500,001 - 1,000,000 @ 10% (0.10)
        Base Imposable: 600,000
        Taxe = (500,000 * 0.01) + (100,000 * 0.10) = 5,000 + 10,000 = 15,000
        """
        irpp = TaxCategory.objects.create(code='IRPP_TEST', name='IRPP Progressif')
        
        # Bracket 1
        TaxRule.objects.create(
            category=irpp,
            rate=Decimal('0.01'),
            bracket_min=Decimal('0'),
            bracket_max=Decimal('500000'),
            valid_from=date(2025, 1, 1)
        )
        # Bracket 2
        TaxRule.objects.create(
            category=irpp,
            rate=Decimal('0.10'),
            bracket_min=Decimal('500000'),
            bracket_max=Decimal('1000000'),
            valid_from=date(2025, 1, 1)
        )

        invoice = Invoice.objects.create(
            company=self.company,
            client_name="Salarié",
            issue_date=date(2025, 3, 27)
        )

        # Ligne de salaire imposable
        InvoiceLine.objects.create(
            invoice=invoice,
            description="Base imposable IRPP",
            quantity=Decimal('1.0'),
            unit_price_ht=Decimal('600000.00'),
            applied_tax_category=irpp
        )

        invoice.refresh_from_db()
        self.assertEqual(invoice.total_tax, Decimal('15000.0000'))
        self.assertEqual(invoice.total_ttc, Decimal('615000.0000'))
