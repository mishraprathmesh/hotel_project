from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.contrib.auth.models import User  # <-- CRITICAL: Imported the User model here

class Room(models.Model):
    ROOM_TYPES = [
        ('DELUXE', 'Deluxe'),
        ('SUPERIOR', 'Superior'),
        ('SUITE', 'Suite'),
    ]
    room_number = models.CharField(max_length=10, unique=True)
    room_type = models.CharField(max_length=20, choices=ROOM_TYPES)
    price_per_night = models.DecimalField(max_digits=8, decimal_places=2) 
    is_available = models.BooleanField(default=True)

    def __str__(self):
        return f"Room {self.room_number} ({self.room_type})"


class Customer(models.Model):
    first_name = models.CharField(max_length=50)
    last_name = models.CharField(max_length=50)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=15)

    def __str__(self):
        return f"{self.first_name} {self.last_name}"


class Booking(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    room = models.ForeignKey(Room, on_delete=models.CASCADE)
    check_in = models.DateField()
    check_out = models.DateField()
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        # Business Logic: Prevent booking if check-out is before check-in
        if self.check_in and self.check_out:
            if self.check_out <= self.check_in:
                raise ValidationError("Check-out date must be after check-in date.")
            
            # Check for overlapping bookings for the same room
            overlapping_bookings = Booking.objects.filter(
                room=self.room,
                check_in__lt=self.check_out,
                check_out__gt=self.check_in
            ).exclude(pk=self.pk)
            
            if overlapping_bookings.exists():
                raise ValidationError("This room is already booked for the selected dates.")

    def save(self, *args, **kwargs):
        self.full_clean()
        # Automatically calculate total price
        if self.check_in and self.check_out:
            nights = (self.check_out - self.check_in).days
            self.total_amount = nights * self.room.price_per_night
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Booking: {self.customer} - Room {self.room.room_number}"


# FIXED: Moved completely outside of the Booking class and indented properly
class HotelProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='hotel_profile')
    hotel_name = models.CharField(max_length=100)
    hotel_number = models.CharField(max_length=15)
    owner_name = models.CharField(max_length=100)

    def __str__(self):
        return self.hotel_name
    