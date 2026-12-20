from datetime import time, timedelta
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.db import transaction

from EduSpace.bookings.models import Booking
from EduSpace.spaces.models import Space, SpacePhoto


def unsplash(photo_id):
    return f"https://images.unsplash.com/{photo_id}?auto=format&fit=crop&w=1400&q=85"


# Demo venues across five categories
DEMO_SPACES = [
    {
        "name": "Pulse Training Hall",
        "legacy_name": "قاعة نبض للتدريب",
        "category": Space.Category.TRAINING,
        "city": "Riyadh",
        "district": "Al Yasmin",
        "address": "Anas Bin Malik Road, Al Yasmin",
        "capacity": 22,
        "layout": "Flexible group tables or classroom rows",
        "amenities": "4K projector, smart whiteboard, high-speed Wi-Fi, coffee service",
        "price_per_hour": "180.00",
        "photo_id": "photo-1758270704851-adff797a2010",
        "credit": "Vitaly Gariev",
        "credit_url": "https://unsplash.com/photos/professor-lecturing-to-students-in-a-classroom-setting-vyuiyIyboc0",
        "description": "A bright, quiet hall for professional courses and development workshops. A large display and clear audio make it easy to move between instructor-led sessions and interactive group work.",
    },
    {
        "name": "Brightpath Learning Classroom",
        "legacy_name": "فصل إشراقة التعليمي",
        "category": Space.Category.CLASSROOM,
        "city": "Riyadh",
        "district": "Al Narjis",
        "address": "Othman Bin Affan Road, Al Narjis",
        "capacity": 28,
        "layout": "Classroom rows facing a large projection screen",
        "amenities": "Whiteboard, projector screen, individual climate control, power outlets",
        "price_per_hour": "135.00",
        "photo_id": "photo-1541829070764-84a7d30dd3f3",
        "credit": "Changbok Ko",
        "credit_url": "https://unsplash.com/photos/empty-university-lecture-hall-desks-F8t2VGnI47I",
        "description": "A comfortable classroom for focused lessons, tutoring and exam preparation. Tiered desks provide a clear view from every seat, with space for notebooks and laptops.",
    },
    {
        "name": "Framework Computer Lab",
        "legacy_name": "معمل تكوين للحاسب",
        "category": Space.Category.LAB,
        "city": "Riyadh",
        "district": "Al Olaya",
        "address": "King Fahd Road, Framework Center",
        "capacity": 16,
        "layout": "Individual computer stations with an instructor desk",
        "amenities": "16 desktop computers, fiber internet, interactive display, headsets",
        "price_per_hour": "220.00",
        "photo_id": "photo-1719159381981-1327b22aff9b",
        "credit": "Haseeb Modi",
        "credit_url": "https://unsplash.com/photos/students-working-in-school-computer-lab-LKySOH0mr38",
        "description": "A technology lab equipped for coding, design and data courses. Every learner gets an individual workstation and a fast connection for hands-on practice.",
    },
    {
        "name": "Atelier Color Art Studio",
        "legacy_name": "استديو لون للفنون",
        "category": Space.Category.STUDIO,
        "city": "Jeddah",
        "district": "Al Rawdah",
        "address": "Prince Sultan Road, Al Rawdah",
        "capacity": 14,
        "layout": "Wide shared tables with individual painting stations",
        "amenities": "Easels, photo lighting, wash sinks, large work tables",
        "price_per_hour": "160.00",
        "photo_id": "photo-1768464706302-4876d5be12f2",
        "credit": "Sobolev Maksim",
        "credit_url": "https://unsplash.com/photos/art-studio-filled-with-paintings-and-supplies-r9BXQCR8g0s",
        "description": "An airy creative studio with natural light for painting, lettering and photography classes. There is room to display work and move comfortably between stations.",
    },
    {
        "name": "Makers Workshop",
        "legacy_name": "ورشة أثر الإبداعية",
        "category": Space.Category.WORKSHOP,
        "city": "Dammam",
        "district": "Al Shati",
        "address": "Gulf Road, Al Shati",
        "capacity": 18,
        "layout": "Reconfigurable shared workbenches",
        "amenities": "Scratch-resistant benches, hand tools, storage lockers, safety gear",
        "price_per_hour": "195.00",
        "photo_id": "photo-1766932901295-d4185660341b",
        "credit": "Luba Glazunova",
        "credit_url": "https://unsplash.com/photos/adults-and-children-crafting-at-tables-with-plants-ukTZrFNqCXU",
        "description": "A hands-on space for craft classes and prototype-making. Sturdy workbenches, shared tools and safety equipment help keep practical sessions organized.",
    },
    {
        "name": "Orbit Seminar Room",
        "legacy_name": "قاعة مدار للاجتماعات",
        "category": Space.Category.TRAINING,
        "city": "Jeddah",
        "district": "Al Zahra",
        "address": "Hira Street, Orbit Center",
        "capacity": 12,
        "layout": "Round discussion table and wireless display",
        "amenities": "Wireless screen sharing, whiteboard, Wi-Fi, acoustic treatment",
        "price_per_hour": "145.00",
        "photo_id": "photo-1705095238223-59cb8e38e2db",
        "credit": "Riztio Novianda",
        "credit_url": "https://unsplash.com/photos/a-classroom-with-tables-chairs-and-a-projector-screen-lr8dxcbO95g",
        "description": "A compact seminar room for discussion-led courses and brainstorming workshops. Its round layout helps every participant join the conversation.",
    },
    {
        "name": "Learning Loft Classroom",
        "legacy_name": "فصل براعم للمهارات",
        "category": Space.Category.CLASSROOM,
        "city": "Dammam",
        "district": "Al Faisaliyah",
        "address": "Omar Bin Al Khattab Road, Learning Loft",
        "capacity": 20,
        "layout": "Collaborative table groups with a reading corner",
        "amenities": "Magnetic whiteboard, learning materials, projector, reading nook",
        "price_per_hour": "110.00",
        "photo_id": "photo-1758270704851-adff797a2010",
        "credit": "Vitaly Gariev",
        "credit_url": "https://unsplash.com/photos/professor-lecturing-to-students-in-a-classroom-setting-vyuiyIyboc0",
        "description": "A welcoming classroom for small-group learning and skills programs. Flexible tables make it easy to switch from a short lesson to a collaborative activity.",
    },
    {
        "name": "Point Discovery Lab",
        "legacy_name": "مختبر نقطة للتجارب",
        "category": Space.Category.LAB,
        "city": "Jeddah",
        "district": "Al Fayha",
        "address": "University Road, Point Science Center",
        "capacity": 12,
        "layout": "Lab stools around shared experiment benches",
        "amenities": "Teaching microscopes, measuring tools, sinks, safety glasses",
        "price_per_hour": "240.00",
        "photo_id": "photo-1643199187247-b3b6009bf0bb",
        "credit": "RUT MIIT",
        "credit_url": "https://unsplash.com/photos/a-room-filled-with-lots-of-computer-monitors-Y6hwl3U1oiU",
        "description": "A small teaching lab for science demonstrations and guided experiments. Easy-clean worktops and shared equipment support practical group lessons.",
    },
    {
        "name": "Lightbox Photography Studio",
        "legacy_name": "استديو ضوء للتصوير",
        "category": Space.Category.STUDIO,
        "city": "Riyadh",
        "district": "Al Mohammadiyah",
        "address": "King Abdullah Road, Al Mohammadiyah",
        "capacity": 10,
        "layout": "Backdrop wall with a clear central shooting area",
        "amenities": "Photo backdrops, continuous lighting, camera stands, reflectors",
        "price_per_hour": "210.00",
        "photo_id": "photo-1771440047988-766001f543a6",
        "credit": "Darien Attridge",
        "credit_url": "https://unsplash.com/photos/art-studio-with-supplies-and-lighting-equipment-hNMiBAfLOuU",
        "description": "A practical studio for photography and content-creation classes. Adjustable lighting and interchangeable backdrops make it easy to demonstrate different setups.",
    },
    {
        "name": "Craft Commons Studio",
        "legacy_name": "مشغل صنعة للحرف",
        "category": Space.Category.WORKSHOP,
        "city": "Jeddah",
        "district": "Al Bawadi",
        "address": "Quraysh Street, Al Bawadi",
        "capacity": 15,
        "layout": "Craft tables around a shared materials station",
        "amenities": "Craft tool kits, heat press, storage shelves, aprons",
        "price_per_hour": "175.00",
        "photo_id": "photo-1766932901295-d4185660341b",
        "credit": "Luba Glazunova",
        "credit_url": "https://unsplash.com/photos/adults-and-children-crafting-at-tables-with-plants-ukTZrFNqCXU",
        "description": "A friendly workshop for handmade products, printmaking and creative skills. Shared supplies are easy to reach, and each participant has room to work.",
    },
]

# Gallery photos and credits by category
GALLERY_PHOTOS = {
    Space.Category.TRAINING: [
        {
            "photo_id": "photo-1705095238223-59cb8e38e2db",
            "caption": "Seminar seating and presentation setup",
            "credit": "Riztio Novianda",
            "credit_url": "https://unsplash.com/photos/a-classroom-with-tables-chairs-and-a-projector-screen-lr8dxcbO95g",
        },
        {
            "photo_id": "photo-1541829070764-84a7d30dd3f3",
            "caption": "Lecture room with tiered seating",
            "credit": "Changbok Ko",
            "credit_url": "https://unsplash.com/photos/empty-university-lecture-hall-desks-F8t2VGnI47I",
        },
    ],
    Space.Category.CLASSROOM: [
        {
            "photo_id": "photo-1758270704851-adff797a2010",
            "caption": "A class in progress",
            "credit": "Vitaly Gariev",
            "credit_url": "https://unsplash.com/photos/professor-lecturing-to-students-in-a-classroom-setting-vyuiyIyboc0",
        },
        {
            "photo_id": "photo-1705095238223-59cb8e38e2db",
            "caption": "Seminar seating and presentation setup",
            "credit": "Riztio Novianda",
            "credit_url": "https://unsplash.com/photos/a-classroom-with-tables-chairs-and-a-projector-screen-lr8dxcbO95g",
        },
    ],
    Space.Category.LAB: [
        {
            "photo_id": "photo-1643199187247-b3b6009bf0bb",
            "caption": "Computer equipment in a learning lab",
            "credit": "RUT MIIT",
            "credit_url": "https://unsplash.com/photos/a-room-filled-with-lots-of-computer-monitors-Y6hwl3U1oiU",
        },
        {
            "photo_id": "photo-1705095238223-59cb8e38e2db",
            "caption": "Instructor presentation setup",
            "credit": "Riztio Novianda",
            "credit_url": "https://unsplash.com/photos/a-classroom-with-tables-chairs-and-a-projector-screen-lr8dxcbO95g",
        },
    ],
    Space.Category.STUDIO: [
        {
            "photo_id": "photo-1771440047988-766001f543a6",
            "caption": "Lighting and creative studio equipment",
            "credit": "Darien Attridge",
            "credit_url": "https://unsplash.com/photos/art-studio-with-supplies-and-lighting-equipment-hNMiBAfLOuU",
        },
        {
            "photo_id": "photo-1766932901295-d4185660341b",
            "caption": "Shared work tables for hands-on activities",
            "credit": "Luba Glazunova",
            "credit_url": "https://unsplash.com/photos/adults-and-children-crafting-at-tables-with-plants-ukTZrFNqCXU",
        },
    ],
    Space.Category.WORKSHOP: [
        {
            "photo_id": "photo-1768464706302-4876d5be12f2",
            "caption": "Creative materials and work surfaces",
            "credit": "Sobolev Maksim",
            "credit_url": "https://unsplash.com/photos/art-studio-filled-with-paintings-and-supplies-r9BXQCR8g0s",
        },
        {
            "photo_id": "photo-1771440047988-766001f543a6",
            "caption": "Lighting and creative studio equipment",
            "credit": "Darien Attridge",
            "credit_url": "https://unsplash.com/photos/art-studio-with-supplies-and-lighting-equipment-hNMiBAfLOuU",
        },
    ],
}


# Create or update demo data without duplicating venues
class Command(BaseCommand):
    help = "Add a local showcase host, organizer, learning spaces and sample bookings. Safe to run more than once."

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        owner, owner_created = User.objects.get_or_create(
            username="demo_owner",
            defaults={"first_name": "EduSpace Host", "email": "owner@eduspace.local"},
        )
        trainer, trainer_created = User.objects.get_or_create(
            username="demo_trainer",
            defaults={"first_name": "Demo Organizer", "email": "trainer@eduspace.local"},
        )
        admin, _ = User.objects.get_or_create(
            username="demo_admin",
            defaults={"first_name": "Demo Admin", "email": "admin@eduspace.local"},
        )
        owner.first_name = "EduSpace Host"
        trainer.first_name = "Demo Organizer"
        owner.save(update_fields=["first_name"])
        trainer.save(update_fields=["first_name"])
        admin_password = os.getenv("EDUSPACE_DEMO_ADMIN_PASSWORD", "EduSpaceAdmin26!")
        admin.is_staff = True
        admin.is_superuser = True
        admin.set_password(admin_password)
        admin.save(update_fields=["is_staff", "is_superuser", "password"])
        owner.set_password(os.getenv("EDUSPACE_DEMO_OWNER_PASSWORD", "EduSpaceDemo26!"))
        owner.save(update_fields=["password"])
        trainer.set_password(
            os.getenv("EDUSPACE_DEMO_TRAINER_PASSWORD", "LearnWithEdu26!")
        )
        trainer.save(update_fields=["password"])

        spaces = []
        for details in DEMO_SPACES:
            values = details.copy()
            legacy_name = values.pop("legacy_name")
            photo_id = values.pop("photo_id")
            credit = values.pop("credit")
            credit_url = values.pop("credit_url")
            Space.objects.filter(owner=owner, name=legacy_name).update(name=values["name"])
            space, _ = Space.objects.update_or_create(
                owner=owner,
                name=values["name"],
                defaults={
                    **values,
                    "photo_url": unsplash(photo_id),
                    "photo_credit": credit,
                    "photo_credit_url": credit_url,
                    "is_published": True,
                },
            )
            spaces.append(space)
            for position, photo in enumerate(
                GALLERY_PHOTOS.get(space.category, []), start=1
            ):
                SpacePhoto.objects.update_or_create(
                    space=space,
                    photo_url=unsplash(photo["photo_id"]),
                    defaults={
                        "caption": photo["caption"],
                        "photo_credit": photo["credit"],
                        "photo_credit_url": photo["credit_url"],
                        "sort_order": position,
                    },
                )

        today = timezone.localdate()
        Booking.objects.update_or_create(
            space=spaces[0],
            organizer=trainer,
            date=today + timedelta(days=5),
            start_time=time(10, 0),
            defaults={
                "end_time": time(12, 0),
                "attendees": 16,
                "activity": Booking.Activity.WORKSHOP,
                "notes": "Presentation skills workshop.",
                "status": Booking.Status.PENDING,
            },
        )
        Booking.objects.update_or_create(
            space=spaces[1],
            organizer=trainer,
            date=today + timedelta(days=8),
            start_time=time(14, 0),
            defaults={
                "end_time": time(16, 0),
                "attendees": 20,
                "activity": Booking.Activity.COURSE,
                "notes": "Introductory course session.",
                "status": Booking.Status.APPROVED,
            },
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Added or updated {len(spaces)} sample spaces across all 5 categories."
            )
        )
        self.stdout.write(
            "Local demo accounts (change these before any public deployment):"
        )
        self.stdout.write("  Admin:    demo_admin / " + os.getenv("EDUSPACE_DEMO_ADMIN_PASSWORD", "EduSpaceAdmin26!"))
        self.stdout.write("  Host:     demo_owner / " + os.getenv("EDUSPACE_DEMO_OWNER_PASSWORD", "EduSpaceDemo26!"))
        self.stdout.write("  Organizer: demo_trainer / " + os.getenv("EDUSPACE_DEMO_TRAINER_PASSWORD", "LearnWithEdu26!"))
