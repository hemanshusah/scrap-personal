# accounts/models.py
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone

class User(AbstractUser):
    phone_number = models.CharField(max_length=20, blank=True)
    organization = models.CharField(max_length=255, blank=True)
    designation = models.CharField(max_length=255, blank=True)
    usage_purpose = models.TextField(blank=True)
    is_email_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'users'

# credits/models.py
class CreditPackage(models.Model):
    name = models.CharField(max_length=100)
    credits = models.IntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    validity_days = models.IntegerField()
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} - {self.credits} credits"

class UserCredit(models.Model):
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE)
    credits_remaining = models.IntegerField(default=0)
    expiry_date = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def is_valid(self):
        return self.credits_remaining > 0 and self.expiry_date > timezone.now()

class CreditTransaction(models.Model):
    TRANSACTION_TYPES = [
        ('PURCHASE', 'Purchase'),
        ('USAGE', 'Usage'),
        ('EXPIRY', 'Expiry'),
    ]

    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE)
    amount = models.IntegerField()
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES)
    payment_id = models.CharField(max_length=255, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

# automation/models.py
class ConnectionRequest(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('SENT', 'Sent'),
        ('FAILED', 'Failed'),
    ]

    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE)
    target_name = models.CharField(max_length=255)
    target_designation = models.CharField(max_length=255, blank=True)
    target_linkedin_url = models.URLField()
    message_sent = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class RateLimit(models.Model):
    user = models.OneToOneField('accounts.User', on_delete=models.CASCADE)
    last_request_time = models.DateTimeField(null=True)
    requests_count = models.IntegerField(default=0)
    cooldown_until = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def can_send_request(self):
        now = timezone.now()
        
        # Check if in cooldown
        if self.cooldown_until and now < self.cooldown_until:
            return False
            
        # Reset count if last request was more than 12 hours ago
        if (not self.last_request_time or 
            (now - self.last_request_time).total_seconds() > 12 * 3600):
            self.requests_count = 0
            
        # Check if exceeded maximum requests
        return self.requests_count < 30

class ActivityLog(models.Model):
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE)
    action_type = models.CharField(max_length=50)
    description = models.TextField()
    ip_address = models.GenericIPAddressField(null=True)
    user_agent = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']