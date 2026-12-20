from django.db.models import Q
from django.utils import timezone


def upcoming_booking_times(prefix=""):
    now = timezone.localtime()
    return Q(**{f"{prefix}date__gt": now.date()}) | Q(
        **{f"{prefix}date": now.date(), f"{prefix}start_time__gt": now.time()}
    )
