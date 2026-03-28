from django.core.management.base import BaseCommand
from decimal import Decimal
from tax_engine.models import TaxCategory, TaxRule

class Command(BaseCommand):
    help = "Seeds official OHADA/CGI 2025 constants and tax rules."

    def handle(self, *args, **options):
        # Configuration temporelle
        VALID_FROM = '2025-01-01'
        
        # Dictionnaire structuré des données (OHADA / CGI 2025)
        # Type: 'const' -> is_fixed_amount = True
        # Type: 'perc' -> is_fixed_amount = False
        TAX_REGISTRY = {
            # 1. Seuils et Constantes (Variables système)
            'LIMIT_FORFAIT_CA': {
                'name': 'Seuil Régime Forfait',
                'desc': 'Seuil maximal de CA pour le régime du forfait (CGI 2025).',
                'rate': Decimal('100000000'),
                'type': 'const',
            },
            'MAX_QUOTIENT': {
                'name': 'Plafond de parts familiales',
                'desc': 'Nombre maximal de parts pour le calcul du quotient familial.',
                'rate': Decimal('6.5'),
                'type': 'const',
            },
            'AMORT_CAR_LIM': {
                'name': 'Plafond Amort. Véhicule Tourisme',
                'desc': 'Base amortissable maximale pour les véhicules de tourisme.',
                'rate': Decimal('40000000'),
                'type': 'const',
            },
            
            # 2. Taux Proportionnels (Taxes & Retenues)
            'WHT_NON_RESIDENT': {
                'name': 'Retenue Services/BNC',
                'desc': 'Retenue à la source sur les rémunérations des prestataires étrangers (20%).',
                'rate': Decimal('0.20'),
                'type': 'perc',
            },
            'OIL_CESSION_RATE': {
                'name': 'Taxe Cession Droits PSC',
                'desc': 'Droit de mutation sur les cessions d\'intérêts pétroliers (10%).',
                'rate': Decimal('0.10'),
                'type': 'perc',
            },
            'PLUS_VALUE_IMM': {
                'name': 'Taxe Plus-values Immobilières',
                'desc': 'Taux d\'imposition des plus-values immobilières résidentielles (10%).',
                'rate': Decimal('0.10'),
                'type': 'perc',
            },
            'TVA_STD': {
                'name': 'TVA Standard',
                'desc': 'Taux standard de la TVA (18%).',
                'rate': Decimal('0.18'),
                'type': 'perc',
            },
            
            # 3. Barème Progressif IRPP (Calcul par tranches)
            'IRPP_P1_RATE': {
                'name': 'IRPP Tranche 1',
                'desc': 'Taux applicable de 0 à 464.000 FCFA (1%).',
                'rate': Decimal('0.01'),
                'type': 'perc',
            },
            'IRPP_P2_RATE': {
                'name': 'IRPP Tranche 2',
                'desc': 'Taux applicable de 464.001 à 1.000.000 FCFA (10%).',
                'rate': Decimal('0.10'),
                'type': 'perc',
            },
            'IRPP_P3_RATE': {
                'name': 'IRPP Tranche 3',
                'desc': 'Taux applicable de 1.000.001 à 3.000.000 FCFA (25%).',
                'rate': Decimal('0.25'),
                'type': 'perc',
            },
            'IRPP_P4_RATE': {
                'name': 'IRPP Tranche 4',
                'desc': 'Taux applicable au-delà de 3.000.000 FCFA (40%).',
                'rate': Decimal('0.40'),
                'type': 'perc',
            },
        }

        self.stdout.write(self.style.SUCCESS('--- OHADA/CGI 2025 Seeding In Progress ---'))

        for code, details in TAX_REGISTRY.items():
            # Idempotence: update_or_create
            category, cat_created = TaxCategory.objects.get_or_create(
                code=code,
                defaults={
                    'name': details['name'],
                    'description': details['desc'],
                }
            )
            
            # Seeding/Update temporal rule
            rule, rule_created = TaxRule.objects.update_or_create(
                category=category,
                valid_from=VALID_FROM,
                valid_until=None,
                defaults={
                    'rate': details['rate'],
                    'is_fixed_amount': (details['type'] == 'const'),
                }
            )

            if rule_created:
                action = "CREATED"
                style = self.style.SUCCESS
            else:
                action = "UPDATED"
                style = self.style.WARNING
            
            rate_display = f"{details['rate']}" if details['type'] == 'const' else f"{details['rate']*100}%"
            self.stdout.write(style(f"[{action}] {code:20} | {rate_display}"))

        self.stdout.write(self.style.SUCCESS('--- OHADA/CGI 2025 Seeding Complete ---'))
