from django.db import models

class CompanyProfile(models.Model):
    name = models.CharField(max_length=255)
    tax_id = models.CharField(max_length=100, blank=True, help_text="Numéro IFU ou équivalent.")
    address = models.TextField(blank=True)

    def __str__(self):
        return self.name
