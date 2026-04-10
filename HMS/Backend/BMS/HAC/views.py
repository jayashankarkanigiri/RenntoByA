
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction
from django.core.files.storage import default_storage
from django.conf import settings
import json
import json
from .models import *
from .serializers import *
from .models import HostelFloorRoom, ApartmentFloorUnit, CommercialFloor,Tenent
from .serializers import (
    OwnerRegistrationSerializer,
    HostelSerializer,
    ApartmentSerializer,
    CommercialSerializer,
    BankSerializer,
    TenentSerializer,
    TenantLoginSerializer,
    OwnerLoginSerializer,TenantBedSerializer,TenantRequestSerializer,JoinRequestSerializer,
)

import uuid
from django.conf import settings
from django.core.mail import send_mail
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import Tenent  # Replace with your user model

@api_view(['POST'])
@transaction.atomic
def register_owner(request):
    print("Request Data:", request.data)
    print("Request Files:", request.FILES)
 
    stay_type = request.data.get("stayType")
 
    if stay_type not in ["hostel", "apartment", "commercial"]:
        return Response({"error": "Invalid stayType"}, status=status.HTTP_400_BAD_REQUEST)
 
    # 1️⃣ OWNER
    owner_serializer = OwnerRegistrationSerializer(data=request.data)
    if not owner_serializer.is_valid():
        transaction.set_rollback(True)
        return Response(owner_serializer.errors, status=status.HTTP_400_BAD_REQUEST)
 
    owner = owner_serializer.save(status='pending')
 
    # 2️⃣ FACILITIES
    FACILITY_FIELDS = [
        "wifi",
        "parking",
        "food",
        "lift",
        "power_backup",
        "security",
        "play_area",
        "mess",
        "laundry",
        "water",
        "ac",
        "non_ac",
    ]
 
    facilities = [
        field for field in FACILITY_FIELDS
        if str(request.data.get(field)).lower() == "true"
    ]
 
    # 3️⃣ SAVE MULTIPLE GALLERY IMAGES
    uploaded_gallery_files = request.FILES.getlist("gallery_images")
    gallery_file_paths = []
 
    for file in uploaded_gallery_files:
        saved_path = default_storage.save(f"property_gallery/{file.name}", file)
        gallery_file_paths.append(saved_path)
 
    # 4️⃣ PROPERTY DATA
    property_data = request.data.dict()
    property_data.pop("facilities", None)
    property_data.pop("gallery_images", None)
 
    property_data["owner"] = owner.id
    property_data["facilities"] = facilities
    property_data["gallery_images"] = gallery_file_paths
 
    if stay_type == "hostel":
        serializer = HostelSerializer(data=property_data)
    elif stay_type == "apartment":
        serializer = ApartmentSerializer(data=property_data)
    else:
        serializer = CommercialSerializer(data=property_data)
 
    if not serializer.is_valid():
        transaction.set_rollback(True)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
 
    property_obj = serializer.save()
 
    # 5️⃣ BANK
    bank_data = request.data.copy()
    bank_data["owner"] = owner.id
 
    bank_serializer = BankSerializer(data=bank_data)
    if not bank_serializer.is_valid():
        transaction.set_rollback(True)
        return Response(bank_serializer.errors, status=status.HTTP_400_BAD_REQUEST)
 
    bank_serializer.save()
 
    # 6️⃣ FLOORS
    building_layout = request.data.get("building_layout")
 
    if building_layout:
        try:
            layout = json.loads(building_layout)
        except json.JSONDecodeError:
            transaction.set_rollback(True)
            return Response(
                {"error": "Invalid building_layout JSON"},
                status=status.HTTP_400_BAD_REQUEST
            )
 
        for floor_data in layout:
            floor_no = floor_data.get("floorNo")
 
            if stay_type == "hostel":
                for room in floor_data.get("rooms", []):
                    HostelFloorRoom.objects.create(
                        owner=owner,
                        hostel=property_obj,
                        floor=floor_no,
                        roomNo=room.get("roomNo"),
                        sharing=room.get("beds")
                    )
 
            elif stay_type == "apartment":
                for flat in floor_data.get("flats", []):
                    ApartmentFloorUnit.objects.create(
                        owner=owner,
                        apartment=property_obj,
                        floor=floor_no,
                        flatNo=flat.get("flatNo"),
                        bhk=flat.get("bhk")
                    )
 
            elif stay_type == "commercial":
                for section in floor_data.get("sections", []):
                    CommercialFloor.objects.create(
                        owner=owner,
                        commercial_property=property_obj,
                        floorNo=floor_no,
                        sectionNo=section.get("sectionNo"),
                        area_sqft=section.get("area")
                    )
 
    return Response(
        {
            "message": "Registration successful. Wait for approval (2 days)",
            "status": owner.status,
            "created_at": owner.created_at,
            "email": owner.email
        },
        status=status.HTTP_201_CREATED
    )

@api_view(['POST'])
def register_tenent(request):
    print("Request Data:", request.data)
    print("Request Files:", request.FILES)

    serializer = TenentSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(
            {
                "message": "Tenent registered successfully",
                "data": serializer.data
            },
            status=status.HTTP_201_CREATED)
    return Response(
        {
            "message": "Validation Error",
            "errors": serializer.errors
        },
        status=status.HTTP_400_BAD_REQUEST
    )


@api_view(['POST'])
def tenant_login(request):

    serializer = TenantLoginSerializer(data=request.data)

    if serializer.is_valid():

        email = serializer.validated_data['email']
        password = serializer.validated_data['password']

        try:
            tenant = Tenent.objects.get(email=email)

            if tenant.password == password:
                return Response({
                    "message": "Login Successful",
                    "tenant_id": tenant.id,
                    "name": tenant.name,
                    "email": tenant.email
                }, status=status.HTTP_200_OK)

            else:
                return Response({
                    "error": "Invalid Password"
                }, status=status.HTTP_400_BAD_REQUEST)

        except Tenent.DoesNotExist:
            return Response({
                "error": "Email not registered"
            }, status=status.HTTP_404_NOT_FOUND)

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
def owner_login(request):
    serializer = OwnerLoginSerializer(data=request.data)
 
    if serializer.is_valid():
        email = serializer.validated_data['email']
        password = serializer.validated_data['password']
 
        try:
            owner = Owners.objects.get(email=email)
           
            if owner.password != password:
                return Response(
                    {"error", "Invalid Password"},
                    status=status.HTTP_400_BAD_REQUEST
                )
           
            if owner.status == "pending":
                return Response(
                    {"error": "Your account is pending approval",
                     "status" : owner.status,
                     "message": "Please wait for the admin to approval"
                     },
                    status=status.HTTP_401_UNAUTHORIZED
                )
            if owner.status == "suspend":
                return Response(
                    {
                        "error" : "Your account is Suspeded",
                        "status" : owner.status,
                        "message" : "Please contact admin"
                    },
                    status = status.HTTP_403_FORBIDDEN
                )
            if owner.status == "active" and owner.password == password:
                return Response(
                    {
                        "message": "Login Successful",
                    },
                    status = status.HTTP_200_OK
                )
           
   
 
           
 
            return Response(
                {"error": "Invalid Password"},
                status=status.HTTP_400_BAD_REQUEST
                )
 
        except Owners.DoesNotExist:
            return Response(
                {"error": "Owner not found"},
                status=status.HTTP_404_NOT_FOUND
            )
 
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
def get_hostel_step3(request, email):

    try:
        owner = Owners.objects.get(email=email)
    except Owners.DoesNotExist:
        return Response({"error": "Owner not found"}, status=404)

    # Get objects safely
    hostel = StayHostelDetails.objects.filter(owner=owner).first()
    apartment = ApartmentStayDetails.objects.filter(owner=owner).first()
    commercial = CommericialDetails.objects.filter(owner=owner).first()

    response_data = {}

    # ================= HOSTEL =================
    if hostel is not None:

        floors = HostelFloorRoom.objects.filter(hostel=hostel)

        layout = {}

        for room in floors:
            floor_no = room.floor

            if floor_no not in layout:
                layout[floor_no] = []

            layout[floor_no].append({
                "roomNo": room.roomNo,
                "beds": room.sharing
            })

        result = []

        for floor_no, rooms in layout.items():
            result.append({
                "floorNo": floor_no,
                "rooms": rooms
            })

        response_data = {
            "property_type": "hostel",
            "building_layout": result
        }

    # ================= APARTMENT =================
    elif apartment is not None:

        floors = ApartmentFloorUnit.objects.filter(apartment=apartment)

        layout = {}

        for flat in floors:
            floor_no = flat.floor

            if floor_no not in layout:
                layout[floor_no] = []

            layout[floor_no].append({
                "flatNo": flat.flatNo,
                "bhk": flat.bhk
            })

        result = []

        for floor_no, flats in layout.items():
            result.append({
                "floorNo": floor_no,
                "flats": flats
            })

        response_data = {
            "property_type": "apartment",
            "building_layout": result
        }

    # ================= COMMERCIAL =================
    elif commercial is not None:

        floors = CommercialFloor.objects.filter(commercial_property=commercial)

        layout = []

        for floor in floors:
            layout.append({
                "floorNo": floor.floorNo,
                "area_sqft": floor.area_sqft
            })

        response_data = {
            "property_type": "commercial",
            "building_layout": layout
        }

    else:
        return Response({"error": "No property found for this owner"}, status=404)

    # ================= OWNER INFO =================
    # response_data["owner"] = {
        
    #     "id": owner.id,
    #     "name": owner.name,
    #     "email": owner.email,
    #     "phone": owner.phone
    # }
    response_data["owner"] = {
    "id": owner.id,
    "name": owner.name,
    "email": owner.email,
    "phone": owner.phone
}

    print("API Response:", response_data)

    return Response(response_data)

@api_view(['GET'])
def get_properties_listing(request):
    property_list = []
 
    def build_gallery_urls(gallery_list):
        if not gallery_list:
            return []
        return [
            request.build_absolute_uri(settings.MEDIA_URL + path)
            for path in gallery_list
        ]
 
    hostels = StayHostelDetails.objects.select_related('owner').all()
    for hostel in hostels:
       property_list.append({
    "id": str(hostel.id),
    "type": "Hostel",
    "hostelType": hostel.hostelType.capitalize() if hostel.hostelType else None,
    "name": hostel.hostelName,
    "address": hostel.location,
    "contact": hostel.owner.phone if hostel.owner else None,
    "owner_email": hostel.owner.email if hostel.owner else None,  # ADD THIS
    "latitude": None,
    "longitude": None,
    "gallery": build_gallery_urls(hostel.gallery_images),
    "isAvailable": True,
    "rating": None,
    "facilities": hostel.facilities if hostel.facilities else [],
})
    apartments = ApartmentStayDetails.objects.select_related('owner').all()
    for apartment in apartments:
        allowed_tenants = None
        if apartment.tenantType == "family":
            allowed_tenants = "FamilyOnly"
        elif apartment.tenantType == "bachelors":
            allowed_tenants = "BachelorsOnly"
 
        property_list.append({
            "id": str(apartment.id),
            "type": "Apartment",
            "name": apartment.apartmentName,
            "address": apartment.location,
            "contact": apartment.owner.phone if apartment.owner else None,
            "owner_email": hostel.owner.email if hostel.owner else None,
            "latitude": None,
            "longitude": None,
            "gallery": build_gallery_urls(apartment.gallery_images),
            "isAvailable": True,
            "rating": None,
            "facilities": apartment.facilities if apartment.facilities else [],
            "allowedTenants": allowed_tenants,
        })
 
    commercials = CommericialDetails.objects.select_related('owner').all()
    for commercial in commercials:
        property_list.append({
            "id": str(commercial.id),
            "type": "Commercial",
            "name": commercial.commercialName,
            "address": commercial.location,
            "contact": commercial.owner.phone if commercial.owner else None,
            "owner_email": hostel.owner.email if hostel.owner else None,
            "latitude": None,
            "longitude": None,
            "gallery": build_gallery_urls(commercial.gallery_images),
            "isAvailable": True,
            "rating": None,
            "facilities": commercial.facilities if commercial.facilities else [],
        })
 
    return Response(
        {
            "count": len(property_list),
            "data": property_list
        },
        status=status.HTTP_200_OK
    )




@api_view(['POST'])
def registerbeds(request):
    print("🔥 Incoming Data:", request.data)
    serializer = TenantBedSerializer(data=request.data)

    if serializer.is_valid():
        serializer.save()
        return Response({
            "message": "Tenant Added Successfully",
            "data": serializer.data
            }, status=status.HTTP_201_CREATED)
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
def registerapartmentbeds(request):
    print("🔥 Incoming Data:", request.data)
    serializer = ApartmentBedSerializer(data=request.data)

    if serializer.is_valid():
        serializer.save()
        return Response({
            "message": "Tenant Added Successfully",
            "data": serializer.data
            }, status=status.HTTP_201_CREATED)
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
def registercommercialbeds(request):
    print("🔥 Incoming Data:", request.data)
    serializer = CommercialBedSerializer(data=request.data)

    if serializer.is_valid():
        serializer.save()
        print("✅ Saved data:", serializer.data)
        return Response({
            "message": "Tenant Added Successfully",
            "data": serializer.data
        }, status=status.HTTP_201_CREATED)
    
    print("❌ Validation errors:", serializer.errors)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
def get_tenantsbeds(request, email):
    tenants = TenantBeds.objects.filter(owner_email=email)
    serializer = TenantBedSerializer(tenants, many=True)

    return Response({
        "message": "Tenants fetched successfully",
        "data": serializer.data
    })

@api_view(['GET'])
def get_apartmentbeds(request, email):
    tenants = ApartmentTenantBeds.objects.filter(owner_email=email)
    serializer = ApartmentBedSerializer(tenants, many=True)
    return Response({
        "message": "Tenants fetched successfully",
        "data": serializer.data
    })

@api_view(['GET'])
def get_commercialbeds(request, email):
    tenants = CommercialTenantBeds.objects.filter(owner_email=email)
    serializer = CommercialBedSerializer(tenants, many=True)
    return Response({
        "message": "Tenants fetched successfully",
        "data": serializer.data
    })


@api_view(['DELETE'])
def delete_hostel_tenant(request, phone):
    try:
        tenant = TenantBeds.objects.get(phone=phone)
    except TenantBeds.DoesNotExist:
        return Response({"error": "Tenant not found"}, status=404)

    tenant.delete()

    return Response({
        "message": "Tenant deleted successfully"
    })


@api_view(['DELETE'])
def delete_apartment_tenant(request, phone):
    tenants = ApartmentTenantBeds.objects.filter(phone=phone)

    if not tenants.exists():
        return Response({"error": "Tenant not found"}, status=status.HTTP_404_NOT_FOUND)

    tenants.delete()

    return Response({
        "message": "Apartment tenant(s) deleted successfully"
    }, status=status.HTTP_200_OK)


@api_view(['DELETE'])
def delete_commercial_tenant(request, phone):
    tenants = CommercialTenantBeds.objects.filter(phone=phone)

    if not tenants.exists():
        return Response({"error": "Tenant not found"}, status=status.HTTP_404_NOT_FOUND)

    tenants.delete()

    return Response({
        "message": "Commercial tenant(s) deleted successfully"
    }, status=status.HTTP_200_OK)

@api_view(['PATCH'])
def update_hostel_tenant(request, phone):
    try:
        tenant = TenantBeds.objects.get(phone=phone)
    except TenantBeds.DoesNotExist:
        return Response({"error": "Tenant not found"}, status=404)

    serializer = TenantBedSerializer(tenant, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response({"message": "Hostel tenant updated successfully", "data": serializer.data})
    return Response(serializer.errors, status=400)

@api_view(['PATCH'])
def update_apartment_tenant(request, phone):
    try:
        tenant = ApartmentTenantBeds.objects.get(phone=phone)
    except ApartmentTenantBeds.DoesNotExist:
        return Response({"error": "Tenant not found"}, status=404)

    serializer = ApartmentBedSerializer(tenant, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response({"message": "Apartment tenant updated successfully", "data": serializer.data})
    return Response(serializer.errors, status=400)


@api_view(['PATCH'])
def update_commercial_tenant(request, phone):
    try:
        tenant = CommercialTenantBeds.objects.get(phone=phone)
    except CommercialTenantBeds.DoesNotExist:
        return Response({"error": "Tenant not found"}, status=404)

    serializer = CommercialBedSerializer(tenant, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response({"message": "Commercial tenant updated successfully", "data": serializer.data})
    return Response(serializer.errors, status=400)


@api_view(['GET'])
def get_all_steps_data(request):
 
    owners = Owners.objects.all()

    all_data = []
 
    for owner in owners:
 
        owner_data = {}
 
        # ================= STEP 1: OWNER =================

        owner_data["owner"] = {

            "id": owner.id,

            "name": owner.name,

            "email": owner.email,

            "phone": owner.phone,

            "image": str(owner.owner_img_field) if owner.owner_img_field else None

        }
 
        # ================= STEP 2: PROPERTY =================

        hostel = StayHostelDetails.objects.filter(owner=owner).first()

        apartment = ApartmentStayDetails.objects.filter(owner=owner).first()

        commercial = CommericialDetails.objects.filter(owner=owner).first()
 
        property_data = {}

        layout_data = {}
 
        # -------- HOSTEL --------

        if hostel:

            property_data = {

                "type": "hostel",

                "name": hostel.hostelName,

                "location": hostel.location,

                "hostelType": hostel.hostelType,

                "facilities": hostel.facilities

            }
 
            floors = HostelFloorRoom.objects.filter(hostel=hostel)
 
            layout = {}

            for room in floors:

                if room.floor not in layout:

                    layout[room.floor] = []
 
                layout[room.floor].append({

                    "roomNo": room.roomNo,

                    "beds": room.sharing

                })
 
            layout_data = [

                {"floorNo": k, "rooms": v} for k, v in layout.items()

            ]
 
        # -------- APARTMENT --------

        elif apartment:

            property_data = {

                "type": "apartment",

                "name": apartment.apartmentName,

                "location": apartment.location,

                "tenantType": apartment.tenantType,

                "facilities": apartment.facilities

            }
 
            floors = ApartmentFloorUnit.objects.filter(apartment=apartment)
 
            layout = {}

            for flat in floors:

                if flat.floor not in layout:

                    layout[flat.floor] = []
 
                layout[flat.floor].append({

                    "flatNo": flat.flatNo,

                    "bhk": flat.bhk

                })
 
            layout_data = [

                {"floorNo": k, "flats": v} for k, v in layout.items()

            ]
 
        # -------- COMMERCIAL --------

        elif commercial:

            property_data = {

                "type": "commercial",

                "name": commercial.commercialName,

                "location": commercial.location,

                "usage": commercial.usage,

                "facilities": commercial.facilities

            }
 
            floors = CommercialFloor.objects.filter(commercial_property=commercial)
 
            layout_data = [

                {

                    "floorNo": f.floorNo,

                    "sectionNo": f.sectionNo,

                    "area_sqft": f.area_sqft

                }

                for f in floors

            ]
 
        else:

            property_data = {"type": None}

            layout_data = []
 
        owner_data["property"] = property_data
 
        # ================= STEP 3: LAYOUT =================

        owner_data["building_layout"] = layout_data
 
        # ================= BANK DETAILS =================

        bank = BankDetails.objects.filter(owner=owner).first()

        if bank:

            owner_data["bank"] = {

                "bankName": bank.bankName,

                "ifsc": bank.ifsc,

                "accountNo": bank.accountNo

            }

        else:

            owner_data["bank"] = None
 
        # ADD TO FINAL LIST

        all_data.append(owner_data)
 
    # ================= PRINT IN CONSOLE =================

    print("\n========= ALL OWNERS FULL DATA =========\n")

    for data in all_data:

        print(data)

        print("--------------------------------------")
 
    return Response(all_data)
 



@api_view(['GET'])
def tenantdetails(request, email):
    tenants = Tenent.objects.filter(email=email)
 
    data = []
    for t in tenants:
        data.append({
            "id": t.id,
            "name": t.name,
            "phone": t.phone,
            "email": t.email,
            "gender": t.gender,
            "status": getattr(t, "status", "pending")
        })
 
    return Response(data)
 
    # ✅ PRINT IN CONSOLE
    print("\n======= TENANTS DATA =======\n")
    for t in tenant_list:
        print(t)
        print("--------------------------")
 
    return Response(tenant_list)

# @api_view(['POST'])
# def update_status(request):
#     tenant_id = request.data.get("id")
#     status_value = request.data.get("status")
 
#     tenant = Tenent.objects.get(id=tenant_id)
#     tenant.status = status_value
#     tenant.save()
 
#     return Response({"message": "Status updated"})
@api_view(['POST'])
def update_status(request):
    tenant_email = request.data.get("tenant_email")
    owner_email = request.data.get("owner_email")
    status_value = request.data.get("status")

    try:
        tenant = Tenent.objects.get(
            tenant_email=tenant_email,
            owner_email=owner_email
        )
        tenant.status = status_value
        tenant.save()

        return Response({"message": "Status updated"})
    except Tenent.DoesNotExist:
        return Response({"error": "Request not found"}, status=404)
    
@api_view(['GET'])
def tenant_by_email(request, email):
    """
    Get all requests for a specific tenant by email.
    """
    try:
        requests = Tenent.objects.filter(email=email)  # filter requests by tenant email
        serializer = TenentSerializer(requests, many=True)
        return Response(serializer.data)
    except Exception as e:
        return Response(
            {"error": str(e)},
            status=status.HTTP_400_BAD_REQUEST
        )


 
@api_view(['GET'])
def owner_admin_list(request):
    owners = Owners.objects.all().order_by('-id')
 
    data = []
    for owner in owners:
        data.append({
            "id": owner.id,
            "owner_name": owner.name,
            "phone": owner.phone,
            "email": owner.email,
            "properties": 1,
            "status": owner.status
        })
 
    return Response(
        {
            "count": len(data),
            "data": data
        },
        status=status.HTTP_200_OK
    )
 
 
 
@api_view(['GET'])
def get_owner_full_details(request, email):
    try:
        owner = Owners.objects.get(email=email)
    except Owners.DoesNotExist:
        return Response(
            {"error": "Owner not found"},
            status=status.HTTP_404_NOT_FOUND
        )
 
    def build_file_url(file_field):
        if file_field:
            try:
                return request.build_absolute_uri(file_field.url)
            except Exception:
                return None
        return None
 
    def build_gallery_urls(gallery_list):
        if not gallery_list:
            return []
        return [
            request.build_absolute_uri(settings.MEDIA_URL + str(path))
            for path in gallery_list
        ]
 
    # ---------------- STEP 1 : OWNER DETAILS ----------------
    step1 = {
        "id": owner.id,
        "name": owner.name,
        "email": owner.email,
        "phone": owner.phone,
        "status": owner.status,
        "owner_img_field": build_file_url(owner.owner_img_field)
    }
 
    # ---------------- STEP 2 : PROPERTY + BANK DETAILS ----------------
    bank = BankDetails.objects.filter(owner=owner).first()
 
    bank_data = None
    if bank:
        bank_data = {
            "bankName": bank.bankName,
            "ifsc": bank.ifsc,
            "accountNo": bank.accountNo
        }
 
    property_data = None
    property_type = None
 
    hostel = StayHostelDetails.objects.filter(owner=owner).first()
    apartment = ApartmentStayDetails.objects.filter(owner=owner).first()
    commercial = CommericialDetails.objects.filter(owner=owner).first()
 
    # ---------------- STEP 3 : BUILDING LAYOUT ----------------
    building_layout = []
 
    if hostel:
        property_type = "hostel"
        property_data = {
            "id": hostel.id,
            "stayType": hostel.stayType,
            "hostelName": hostel.hostelName,
            "location": hostel.location,
            "hostelType": hostel.hostelType,
            "facilities": hostel.facilities if hostel.facilities else [],
            "owner_ship_proof": build_file_url(hostel.owner_ship_proof),
            "gallery_images": build_gallery_urls(hostel.gallery_images),
        }
 
        floors = HostelFloorRoom.objects.filter(hostel=hostel).order_by("floor", "roomNo")
        floor_map = {}
 
        for room in floors:
            if room.floor not in floor_map:
                floor_map[room.floor] = []
 
            floor_map[room.floor].append({
                "roomNo": room.roomNo,
                "beds": room.sharing
            })
 
        for floor_no, rooms in floor_map.items():
            building_layout.append({
                "floorNo": floor_no,
                "rooms": rooms
            })
 
    elif apartment:
        property_type = "apartment"
        property_data = {
            "id": apartment.id,
            "stayType": apartment.stayType,
            "apartmentName": apartment.apartmentName,
            "location": apartment.location,
            "tenantType": apartment.tenantType,
            "facilities": apartment.facilities if apartment.facilities else [],
            "owner_ship_proof": build_file_url(apartment.owner_ship_proof),
            "gallery_images": build_gallery_urls(apartment.gallery_images),
        }
 
        floors = ApartmentFloorUnit.objects.filter(apartment=apartment).order_by("floor", "flatNo")
        floor_map = {}
 
        for flat in floors:
            if flat.floor not in floor_map:
                floor_map[flat.floor] = []
 
            floor_map[flat.floor].append({
                "flatNo": flat.flatNo,
                "bhk": flat.bhk
            })
 
        for floor_no, flats in floor_map.items():
            building_layout.append({
                "floorNo": floor_no,
                "flats": flats
            })
 
    elif commercial:
        property_type = "commercial"
        property_data = {
            "id": commercial.id,
            "stayType": commercial.stayType,
            "commercialName": commercial.commercialName,
            "location": commercial.location,
            "usage": commercial.usage,
            "facilities": commercial.facilities if commercial.facilities else [],
            "owner_ship_proof": build_file_url(commercial.owner_ship_proof),
            "gallery_images": build_gallery_urls(commercial.gallery_images),
        }
 
        floors = CommercialFloor.objects.filter(
            commercial_property=commercial
        ).order_by("floorNo", "sectionNo")
 
        floor_map = {}
 
        for section in floors:
            if section.floorNo not in floor_map:
                floor_map[section.floorNo] = []
 
            floor_map[section.floorNo].append({
                "sectionNo": section.sectionNo,
                "area_sqft": section.area_sqft
            })
 
        for floor_no, sections in floor_map.items():
            building_layout.append({
                "floorNo": floor_no,
                "sections": sections
            })
 
    else:
        return Response(
            {"error": "No property found for this owner"},
            status=status.HTTP_404_NOT_FOUND
        )
 
    response_data = {
        "message": "Owner full details fetched successfully",
        "property_type": property_type,
        "step1": step1,
        "step2": {
            "property_details": property_data,
            "bank_details": bank_data
        },
        "step3": {
            "building_layout": building_layout
        }
    }
 
    return Response(response_data, status=status.HTTP_200_OK)
 
@api_view(['PATCH'])
def update_owner_status(request, email):
    try:
        owner = Owners.objects.get(email=email)
    except Owners.DoesNotExist:
        return Response({"error": "Owner not found"}, status=404)
 
    new_status = request.data.get("status")
 
    if not new_status:
        return Response({"error": "Status required"}, status=400)
 
    allowed_statuses = ["active", "pending", "suspend"]
 
    if new_status not in allowed_statuses:
        return Response({
            "error": "Invalid status",
            "allowed": allowed_statuses
        }, status=400)
 
    owner.status = new_status
    owner.save()
 
    return Response({
        "message": "Status updated",
        "email": owner.email,
        "status": owner.status
    })
 
 
 
from datetime import timedelta
from django.utils.timezone import now
 
 
@api_view(['GET'])
def check_owner_status(request, email):
    try:
        owner = Owners.objects.get(email=email)
    except Owners.DoesNotExist:
        return Response({"error": "Owner not found"}, status=404)
 
    remaining_time = (owner.created_at + timedelta(days=2)) - now()
    remaining_seconds = int(remaining_time.total_seconds())
 
    if remaining_seconds < 0:
        remaining_seconds = 0
 
    return Response({
        "status": owner.status,
        "time_left_seconds": remaining_seconds
    })
 
 
@api_view(['POST'])
def update_request_status(request):
    request_id = request.data.get("id")
    status_value = request.data.get("status")
 
    try:
        req = JoinRequest.objects.get(id=request_id)
        req.status = status_value
        req.save()
        return Response({"message": "Status updated"})
    except JoinRequest.DoesNotExist:
        return Response({"error": "Request not found"}, status=404)
 


@api_view(['GET'])
def tenantdetails(request, email):
    tenants = Tenent.objects.filter(email=email)
 
    data = []
    for t in tenants:
        data.append({
            "id": t.id,
            "name": t.name,
            "phone": t.phone,
            "email": t.email,
            "gender": t.gender,
            "status": getattr(t, "status", "pending")
        })
 
    return Response(data)
 
 
 
# @api_view(['POST'])
# def send_join_request(request):
#     tenant_email = request.data.get("tenant_email")
#     owner_email = request.data.get("owner_email")
#     property_name = request.data.get("property_name")
 
#     try:
#         tenant = Tenent.objects.get(email=tenant_email)
#         owner = Owners.objects.get(email=owner_email)
#     except:
#         return Response({"error": "User not found"}, status=400)
 
#     JoinRequest.objects.create(
#         tenant=tenant,
#         owner=owner,
#         property_name=property_name,
#         status="pending"
#     )
#     print("REQUEST DATA:", request.data)
#     print("TENANT:", tenant_email)
#     print("OWNER:", owner_email)
 
#     return Response({"message": "Request sent successfully"})

@api_view(['POST'])
def send_join_request(request):
    print("REQUEST DATA:", request.data)
 
    tenant_email = request.data.get("tenant_email")
    owner_email = request.data.get("owner_email")
    property_name = request.data.get("property_name")
    property_type = request.data.get("property_type")
    check_in = request.data.get("check_in")
    check_out = request.data.get("check_out")
    sharing = request.data.get("sharing")
    flat = request.data.get("flat")
    section = request.data.get("section")
 
    if not tenant_email or not owner_email:
        return Response({"error": "Missing email fields"}, status=400)
 
    try:
        tenant = Tenent.objects.get(email=tenant_email)
    except Tenent.DoesNotExist:
        return Response({"error": "Tenant not found"}, status=400)
 
    try:
        owner = Owners.objects.get(email=owner_email)
    except Owners.DoesNotExist:
        return Response({"error": "Owner not found"}, status=400)
 
    JoinRequest.objects.create(
        tenant=tenant,
        owner=owner,
        property_name=property_name,
        property_type=property_type,
        check_in=check_in,
        check_out=check_out,
        sharing=sharing,
        flat=flat,
        section=section,
        status="pending"
    )
     # 🔥 ADD THIS (IMPORTANT)
    tenant.owner = owner
    tenant.save()
 
    return Response({"message": "Request sent successfully"})

 
@api_view(['GET'])
def owner_requests(request, email):
    owner = Owners.objects.get(email=email)
 
    requests = JoinRequest.objects.filter(owner=owner).order_by('-created_at')
 
    data = []
    for r in requests:
        data.append({
            "id": r.id,
            "name": r.tenant.name,
            "email": r.tenant.email,
            "phone": r.tenant.phone,
            "status": r.status,
            "propertyName": r.property_name,
            "propertyType": r.property_type,
            "checkIn": r.check_in,
            "checkOut": r.check_out,
            "sharing": r.sharing,
            "flat": r.flat,
            "section": r.section,
            "created_at": r.created_at
        })
 
    return Response(data)
 


@api_view(['GET'])
def tenant_notifications(request, email):
    tenant = Tenent.objects.get(email=email)

    requests = JoinRequest.objects.filter(tenant=tenant).order_by('-created_at')

    data = []
    for r in requests:
        data.append({
            "id": r.id,
            "propertyName": r.property_name,
            "status": r.status,
            "owner_email": r.owner.email,
            "created_at": r.created_at
        })

    return Response(data)



@api_view(['POST'])
def create_issue(request):
    data = request.data
    files = request.FILES 
    try:
        tenant_id = data.get("tenant_id")
        email = data.get("email")

        tenant = None
        if tenant_id: 
            tenant = Tenent.objects.get(id=tenant_id)
        elif email:
            tenant = Tenent.objects.get(email=email)
        
        if not tenant:
            return Response({"error": "Tenant not found"}, status=404)
        if not tenant.owner:
            return Response(
                {"error": "Tenant not assigned to any owner"},
                status=400
            )
        # Default to first owner for now
        # owner = Owners.objects.first()
        owner = tenant.owner
        image = files.get("image")
        issue = Issue.objects.create(
            tenant=tenant,
            owner=owner,
            title=data.get("title"),
            description=data.get("description"),
            severity=data.get("severity", "Medium"), # Expect 'severity' from frontend
            status="Open",
            image=image
        )

        return Response({"message": "Issue created successfully"}, status=201)

    except Tenent.DoesNotExist:
        return Response({"error": "Tenant not found"}, status=404)
    except Exception as e:
        print("Create Issue Error:", e)
        return Response({"error": str(e)}, status=400)
    

@api_view(['GET'])
def tenant_issues(request, email):
    try:
        tenant = Tenent.objects.get(email=email)
    except Tenent.DoesNotExist:
        return Response({"error": "Tenant not found"}, status=400)

    issues = Issue.objects.filter(tenant=tenant).order_by('-created_at')
    serializer = IssueSerializer(issues, many=True)
    return Response(serializer.data)


@api_view(['GET'])
def owner_issues(request, email):
    try:
        owner = Owners.objects.get(email=email)
    except Owners.DoesNotExist:
        return Response({"error": "Owner not found"}, status=404)

    # ✅ Only this owner's issues
    issues = Issue.objects.filter(owner=owner).order_by('-created_at')

    data = []
    for i in issues:
        data.append({
            "id": i.id,
            "title": i.title,
            "description": i.description,
            "severity": i.severity,
            "status": i.status,
            "tenant_name": i.tenant.name if i.tenant else "Unknown",
            "tenant_email": i.tenant.email if i.tenant else "N/A",
            "tenant_phone": i.tenant.phone if i.tenant else "N/A",
            "owner_comment": i.owner_comment,
            "date": i.created_at
        })

    return Response(data)

@api_view(['PATCH'])
def update_issue_status(request, issue_id):
    try:
        issue = Issue.objects.get(id=issue_id)
    except Issue.DoesNotExist:
        return Response({"error": "Issue not found"}, status=404)

    status_value = request.data.get("status")

    if status_value not in ["Pending", "In Progress", "Completed"]:
        return Response({"error": "Invalid status"}, status=400)

    issue.status = status_value
    issue.save()

    return Response({"message": "Status updated"})


# @api_view(['PATCH'])
# def update_issue_comment(request, issue_id):
#     try:
#         issue = Issue.objects.get(id=issue_id)
#     except Issue.DoesNotExist:
#         return Response({"error": "Issue not found"}, status=404)

#     comment = request.data.get("owner_comment")

#     issue.owner_comment = comment
#     issue.save()

#     return Response({"message": "Comment updated"})


@api_view(['PATCH'])
def update_issue_comment(request, issue_id):
    try:
        issue = Issue.objects.get(id=issue_id)
    except Issue.DoesNotExist:
        return Response({"error": "Issue not found"}, status=404)

    print("DATA:", request.data)  # 🔍 MUST PRINT

    comment = request.data.get("owner_comment")

    if not comment:
        return Response({"error": "Comment required"}, status=400)

    issue.owner_comment = comment
    issue.save()

    return Response({
        "message": "Comment updated successfully",
        "owner_comment": issue.owner_comment
    }, status=200)




@api_view(['DELETE'])
def delete_issue(request, issue_id):
    try:
        issue = Issue.objects.get(id=issue_id)
    except Issue.DoesNotExist:
        return Response({"error": "Issue not found"}, status=404)
 
    issue.delete()
    return Response({"message": "Issue deleted successfully"}, status=200)



@api_view(['PATCH'])
def update_issue(request, id):
    try:
        issue = Issue.objects.get(id=id)
    except Issue.DoesNotExist:
        return Response({"error": "Issue not found"}, status=404)

    data = request.data.copy()

    # ✅ handle image manually
    if 'image' in request.FILES:
        issue.image = request.FILES['image']

    serializer = IssueSerializer(issue, data=data, partial=True)

    if serializer.is_valid():
        serializer.save()
        return Response({"message": "Issue updated successfully"})

    return Response(serializer.errors, status=400)


@api_view(['GET'])
def check_request_status(request, tenant_email, owner_email):
    try:
        tenant = Tenent.objects.get(email=tenant_email)
        owner = Owners.objects.get(email=owner_email)
        
        # Get the latest request
        join_req = JoinRequest.objects.filter(tenant=tenant, owner=owner).order_by('-created_at').first()
        
        if join_req:
            return Response({"status": join_req.status})
        else:
            return Response({"status": "none"})
            
    except Exception as e:
        return Response({"status": "none", "error": str(e)})


@api_view(['POST'])
def withdraw_request(request):
    tenant_email = request.data.get("tenant_email")
    owner_email = request.data.get("owner_email")
    
    try:
        tenant = Tenent.objects.get(email=tenant_email)
        owner = Owners.objects.get(email=owner_email)
        
        # Update status to 'withdrawn' instead of deleting
        JoinRequest.objects.filter(tenant=tenant, owner=owner, status__in=['pending', 'accepted', 'allotted']).update(status='withdrawn')
        
        return Response({"message": "Request withdrawn successfully"})
    except Exception as e:
        return Response({"error": str(e)}, status=400)

        

 
# -----------------------------
# Step 1: Send Reset Password Email
# -----------------------------
@api_view(['POST'])
def forgot_password(request):
    email = request.data.get('email')
    if not email:
        return Response({"message": "Email is required"}, status=400)
 
    try:
        user = Tenent.objects.get(email=email)
    except Tenent.DoesNotExist:
        return Response({"message": "Email not found"}, status=404)
 
    # Generate a unique token
    token = str(uuid.uuid4())
    user.reset_token = token
    user.save()
 
    # Deep link to React Native app
    reset_link = f"https://chatgpt.com/{token}"
 
    # Send email
    send_mail(
        subject="Password Reset",
        message=f"Click here to reset your password: {reset_link}",
        from_email=settings.EMAIL_HOST_USER,
        recipient_list=[email],
    )
 
    return Response({"message": "Reset link sent to email"})
 
 
# -----------------------------
# Step 2: Reset Password
# -----------------------------
@api_view(['POST'])
def reset_password(request, token):
    new_password = request.data.get('newPassword')
    if not new_password:
        return Response({"message": "New password is required"}, status=400)
 
    try:
        user = Tenent.objects.get(reset_token=token)
    except Tenent.DoesNotExist:
        return Response({"message": "Invalid or expired token"}, status=400)
 
    # Update password and clear token
    user.set_password(new_password)  # If using Django's AbstractUser, otherwise: user.password = new_password
    user.reset_token = ""
    user.save()
 
    return Response({"message": "Password has been reset successfully"})

@api_view(['DELETE'])
def delete_tenent_request(request, email):
    # Update JoinRequest status so the owner can still see it as 'withdrawn'
    tenantsreq = JoinRequest.objects.filter(tenant__email=email)
    tenantsbed = TenantBeds.objects.filter(email=email)
    
    if not tenantsreq.exists() and not tenantsbed.exists():
        return Response(
            {"error": "Tenant not found"},
            status=status.HTTP_404_NOT_FOUND
        )
        
    deleted_req_count = tenantsreq.count()
    deleted_bed_count = tenantsbed.count()
 
    # Update JoinRequest status instead of deleting, so the owner sees it as withdrawn
    tenantsreq.update(status='withdrawn')
    
    # Still delete the bed allotment if requested
    tenantsbed.delete()
 
    return Response({
        "message": "Tenant request(s) withdrawn/deleted successfully",
        "join_requests_withdrawn": deleted_req_count,
        "beds_deleted": deleted_bed_count
    }, status=status.HTTP_200_OK)