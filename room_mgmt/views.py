from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.models import User
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseBadRequest
from datetime import datetime
from .models import Room, Booking, Customer, HotelProfile

# ==========================================
# 1. AUTHENTICATION & ROUTING GATEWAY
# ==========================================

@login_required
def gateway_router(request):
    """Checks whether the logged-in user is staff or customer and redirects."""
    if request.user.is_staff:
        return redirect('staff_dashboard')
    return redirect('customer_dashboard')


def register_view(request):
    """Handles account creation and seamlessly maps individual profile types."""
    if request.method == "POST":
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        role = request.POST.get('role')  # 'CUSTOMER' or 'STAFF'
        
        # Capture form values so we can send them back if validation fails
        form_data = request.POST
        
        # 1. Validation Checks
        if User.objects.filter(username=username).exists():
            return render(request, 'room_mgmt/register.html', {
                'error': 'Username already exists.',
                'form_data': form_data
            })
            
        if User.objects.filter(email=email).exists():
            return render(request, 'room_mgmt/register.html', {
                'error': 'Email already registered.',
                'form_data': form_data
            })
            
        # 2. Create base login record
        user = User.objects.create_user(username=username, email=email, password=password)
        
        # 3. Process split information based on role selected
        if role == 'STAFF':
            user.is_staff = True
            # Set corporate owner info to standard profile fields as an optional backup
            user.first_name = request.POST.get('owner_name', '')
            user.save()
            
            # Save the extended structural details to your new model
            HotelProfile.objects.create(
                user=user,
                hotel_name=request.POST.get('hotel_name'),
                hotel_number=request.POST.get('hotel_number'),
                owner_name=request.POST.get('owner_name')
            )
            
        else:
            # Customer path
            user.first_name = request.POST.get('first_name')
            user.last_name = request.POST.get('last_name')
            user.save()
            
            Customer.objects.get_or_create(
                email=user.email,
                defaults={
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'phone': request.POST.get('phone', '0000000000')
                }
            )
            
        # 4. Log user in and send them through the automated gateway router
        login(request, user)
        return redirect('home')
        
    return render(request, 'room_mgmt/register.html')


# ==========================================
# 2. SEGREGATED DASHBOARDS
# ==========================================

@login_required
def staff_dashboard(request):
    """Dashboard displaying hotel operations for management staff."""
    if not request.user.is_staff:
        return redirect('customer_dashboard')
        
    total_rooms = Room.objects.count()
    active_bookings = Booking.objects.select_related('customer', 'room').all()
    
    context = {
        'total_rooms': total_rooms,
        'active_bookings': active_bookings
    }
    return render(request, 'room_mgmt/staff_dashboard.html', context)


@login_required
def customer_dashboard(request):
    """Dashboard displaying booking options and history for customers."""
    if request.user.is_staff:
        return redirect('staff_dashboard')
        
    available_rooms = Room.objects.filter(is_available=True)
    my_bookings = Booking.objects.filter(customer__email=request.user.email).select_related('room')
    
    context = {
        'available_rooms': available_rooms,
        'my_bookings': my_bookings
    }
    return render(request, 'room_mgmt/customer_dashboard.html', context)


# ==========================================
# 3. TRANSACTIONAL LOGIC
# ==========================================

@login_required
def create_booking(request):
    """Processes room booking submissions from customers."""
    if request.method == "POST":
        room_id = request.POST.get('room_id')
        check_in_str = request.POST.get('check_in')
        check_out_str = request.POST.get('check_out')
        
        if not all([room_id, check_in_str, check_out_str]):
            return HttpResponseBadRequest("Missing required booking fields.")
            
        try:
            customer, created = Customer.objects.get_or_create(
                email=request.user.email,
                defaults={
                    'first_name': request.user.first_name or request.user.username,
                    'last_name': request.user.last_name or '',
                    'phone': '0000000000'
                }
            )
            
            room = get_object_or_404(Room, id=room_id, is_available=True)
            check_in = datetime.strptime(check_in_str, "%Y-%m-%d").date()
            check_out = datetime.strptime(check_out_str, "%Y-%m-%d").date()
            
            booking = Booking(
                customer=customer,
                room=room,
                check_in=check_in,
                check_out=check_out
            )
            booking.save()
            
            room.is_available = False
            room.save()
            
            return redirect('customer_dashboard')
            
        except Exception as e:
            return HttpResponseBadRequest(f"Booking failed: {e}")
            
    return redirect('customer_dashboard')


# ==========================================
# 4. INVENTORY MANAGEMENT (NEW)
# ==========================================
@login_required
def bulk_add_rooms_view(request):
    """Enables bulk generation of hotel rooms organized across multiple floors."""
    if not request.user.is_staff:
        return redirect('customer_dashboard')
        
    if request.method == "POST":
        room_type = request.POST.get('room_type')
        price_per_night = request.POST.get('price_per_night')
        
        # Extract corresponding arrays out of the POST query dict
        floors_list = request.POST.getlist('floors[]')
        rooms_count_list = request.POST.getlist('rooms_count[]')
        
        created_count = 0
        skipped_rooms = []
        
        try:
            # Loop through every dynamic floor block input submitted
            for index in range(len(floors_list)):
                floor_num = str(floors_list[index]).strip()
                total_rooms_on_floor = int(rooms_count_list[index])
                
                # Auto generate room names sequentially (e.g., floor 2 -> 201, 202, 203)
                for room_idx in range(1, total_rooms_on_floor + 1):
                    # Formats index as two digits: 1 -> "01", 10 -> "10"
                    room_number = f"{floor_num}{room_idx:02d}"
                    
                    # Prevent crashes due to hard room number collisions
                    if not Room.objects.filter(room_number=room_number).exists():
                        Room.objects.create(
                            room_number=room_number,
                            room_type=room_type,
                            price_per_night=price_per_night,
                            is_available=True
                        )
                        created_count += 1
                    else:
                        skipped_rooms.append(room_number)
                        
            if skipped_rooms:
                # If duplicate rooms are found, show a soft notification error banner
                return render(request, 'room_mgmt/bulk_add_rooms.html', {
                    'error': f'Partially completed: Generated {created_count} rooms. Skipped duplicates: {", ".join(skipped_rooms)}'
                })
                
            return redirect('staff_dashboard')
            
        except Exception as e:
            return render(request, 'room_mgmt/bulk_add_rooms.html', {
                'error': f'Bulk operation failed safely midway: {e}'
            })
            
    return render(request, 'room_mgmt/bulk_add_rooms.html')
@login_required
def add_room_view(request):
    """Enables hotel management staff to expand inventory by adding new rooms."""
    # Safety Check: Redirect regular customers back to their dashboard safely
    if not request.user.is_staff:
        return redirect('customer_dashboard')
        
    if request.method == "POST":
        room_number = request.POST.get('room_number')
        room_type = request.POST.get('room_type')
        price_per_night = request.POST.get('price_per_night')
        is_available = request.POST.get('is_available') == 'on'  # Resolves checkbox switch state cleanly
        
        # Validation: Verify uniqueness before executing database insertions
        if Room.objects.filter(room_number=room_number).exists():
            return render(request, 'room_mgmt/add_room.html', {
                'error': f'Room Configuration Error: Room "{room_number}" already exists in inventory.'
            })
            
        try:
            # Commit the record entry to the database structure
            Room.objects.create(
                room_number=room_number,
                room_type=room_type,
                price_per_night=price_per_night,
                is_available=is_available
            )
            return redirect('staff_dashboard')
            
        except Exception as e:
            return render(request, 'room_mgmt/add_room.html', {
                'error': f'An execution error occurred while processing: {e}'
            })
            
    return render(request, 'room_mgmt/add_room.html')