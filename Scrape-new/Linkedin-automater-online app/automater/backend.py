# app/models.py
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator

class User(AbstractUser):
    credit_balance = models.IntegerField(default=0)
    is_premium = models.BooleanField(default=False)
    linkedin_email = models.EmailField(null=True, blank=True)
    linkedin_password = models.CharField(max_length=255, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class CreditPackage(models.Model):
    name = models.CharField(max_length=100)
    credits = models.IntegerField(validators=[MinValueValidator(1)])
    price = models.DecimalField(max_digits=10, decimal_places=2)
    is_active = models.BooleanField(default=True)

class Transaction(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    package = models.ForeignKey(CreditPackage, on_delete=models.SET_NULL, null=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    credits = models.IntegerField()
    status = models.CharField(max_length=20)  # success, pending, failed
    created_at = models.DateTimeField(auto_now_add=True)

class AutomationTask(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    keywords = models.CharField(max_length=255)
    connection_note = models.TextField()
    max_requests = models.IntegerField()
    credits_used = models.IntegerField()
    status = models.CharField(max_length=20)  # pending, running, completed, failed
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

class ConnectedProfile(models.Model):
    task = models.ForeignKey(AutomationTask, on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    company = models.CharField(max_length=255)
    profile_url = models.URLField()
    connection_time = models.DateTimeField()

# app/serializers.py
from rest_framework import serializers
from .models import *

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'credit_balance', 'is_premium')
        read_only_fields = ('credit_balance', 'is_premium')

class CreditPackageSerializer(serializers.ModelSerializer):
    class Meta:
        model = CreditPackage
        fields = '__all__'

class AutomationTaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = AutomationTask
        fields = '__all__'
        read_only_fields = ('user', 'credits_used', 'status')

# app/views.py
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import *
from .serializers import *
from .tasks import run_linkedin_automation

class AutomationTaskViewSet(viewsets.ModelViewSet):
    serializer_class = AutomationTaskSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return AutomationTask.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        user = self.request.user
        credits_needed = serializer.validated_data['max_requests']
        
        if user.credit_balance < credits_needed:
            raise ValidationError("Insufficient credits")
            
        task = serializer.save(
            user=user,
            credits_used=credits_needed,
            status='pending'
        )
        
        # Deduct credits
        user.credit_balance -= credits_needed
        user.save()
        
        # Queue automation task
        run_linkedin_automation.delay(task.id)

class CreditPackageViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = CreditPackage.objects.filter(is_active=True)
    serializer_class = CreditPackageSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    @action(detail=True, methods=['post'])
    def purchase(self, request, pk=None):
        package = self.get_object()
        
        # Integrate with payment gateway (e.g., Stripe)
        try:
            # Process payment
            Transaction.objects.create(
                user=request.user,
                package=package,
                amount=package.price,
                credits=package.credits,
                status='success'
            )
            
            request.user.credit_balance += package.credits
            request.user.save()
            
            return Response({'status': 'success'})
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

# app/tasks.py
from celery import shared_task
from .models import AutomationTask, User
from .linkedin_automater import LinkedInAutomater
from datetime import datetime

@shared_task
def run_linkedin_automation(task_id):
    task = AutomationTask.objects.get(id=task_id)
    user = task.user
    
    try:
        automater = LinkedInAutomater()
        automater.initialize_driver()
        
        # Login to LinkedIn
        if not automater.login(user.linkedin_email, user.linkedin_password):
            raise Exception("LinkedIn login failed")
            
        # Send connection requests
        requests_sent = automater.send_connection_requests(
            task.keywords,
            task.connection_note,
            task.max_requests
        )
        
        # Save connected profiles
        for profile in automater.connected_profiles:
            ConnectedProfile.objects.create(
                task=task,
                name=profile['name'],
                company=profile['company'],
                profile_url=profile['profile_url'],
                connection_time=profile['connection_time']
            )
            
        task.status = 'completed'
        task.completed_at = datetime.now()
        task.save()
        
    except Exception as e:
        task.status = 'failed'
        task.save()
        
        # Refund credits on failure
        user.credit_balance += task.credits_used
        user.save()
        
    finally:
        if automater:
            automater.close()