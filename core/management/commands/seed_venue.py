from django.core.management.base import BaseCommand
from core.models import Venue, Seat


VENUES = [
    {
        "name": "Block 15 - Floor 2 - LWF",
        "sections": [("left", 11, 7), ("center", 10, 4), ("right", 11, 7)],
    },
    {
        "name": "Block 15 - Floor 2 - RWF",
        "sections": [("left", 11, 7), ("center", 10, 4), ("right", 11, 7)],
    },
    {
        "name": "Block 15 - Floor 3 - LWF",
        "sections": [("left", 10, 8), ("center", 11, 11), ("right", 10, 8)],
    },
    {
        "name": "Block 15 - Floor 3 - RWF",
        "sections": [("left", 10, 8), ("center", 11, 11), ("right", 10, 8)],
    },
    {
        "name": "Block 15 - Floor 4 - LWF",
        "sections": [("left", 10, 8), ("center", 11, 11), ("right", 10, 8)],
    },
    {
        "name": "Block 15 - Floor 4 - RWF",
        "sections": [("left", 10, 8), ("center", 11, 11), ("right", 10, 8)],
    },
    {
        "name": "Class 1",
        "sections": [("left", 16, 4), ("center", 16, 4), ("right", 16, 4)],
    },
    {
        "name": "Class 2",
        "sections": [("left", 16, 4), ("center", 16, 4), ("right", 16, 4)],
    },
    {
        "name": "Class 3",
        "sections": [("left", 16, 4), ("center", 16, 4), ("right", 16, 4)],
    },
    {
        "name": "Class 4",
        "sections": [("left", 16, 4), ("center", 16, 4), ("right", 16, 4)],
    },
    {
        "name": "Class 5",
        "sections": [("left", 12, 7), ("right", 12, 7)],
    },
    {
        "name": "Class 6",
        "sections": [("left", 12, 7), ("right", 12, 7)],
    },
    {
        "name": "Class 7",
        "sections": [("left", 12, 7), ("right", 12, 7)],
    },
    {
        "name": "Class 8",
        "sections": [("left", 14, 9), ("right", 14, 9)],
    },
    {
        "name": "Block 21",
        "sections": [("left", 14, 9), ("right", 14, 9)],
    },
    {
        "name": "Block 18",
        "sections": [("left", 21, 4), ("center", 21, 4), ("right", 21, 4)],
    },
    {
        "name": "Block 20",
        "sections": [("left", 21, 4), ("center", 21, 4), ("right", 21, 4)],
    },
    {
        "name": "Block 19",
        "sections": [("left", 16, 9), ("right", 16, 9)],
    },
]


class Command(BaseCommand):
    help = "Seed all real college venues and their seats"

    def handle(self, *args, **options):
        for venue_data in VENUES:
            total_seats = sum(rows * seats_per_row for _, rows, seats_per_row in venue_data["sections"])

            venue, created = Venue.objects.get_or_create(
                name=venue_data["name"],
                defaults={"total_seats": total_seats},
            )
            if not created:
                venue.total_seats = total_seats
                venue.save()

            seats_created = 0
            for section, rows, seats_per_row in venue_data["sections"]:
                for row_number in range(1, rows + 1):
                    for seat_in_row in range(1, seats_per_row + 1):
                        _, was_created = Seat.objects.get_or_create(
                            venue=venue,
                            section=section,
                            row_number=row_number,
                            seat_in_row=seat_in_row,
                        )
                        if was_created:
                            seats_created += 1

            self.stdout.write(
                self.style.SUCCESS(
                    f"{venue.name}: {total_seats} seats expected, {seats_created} new seats created"
                )
            )

        self.stdout.write(self.style.SUCCESS("All venues seeded successfully!"))