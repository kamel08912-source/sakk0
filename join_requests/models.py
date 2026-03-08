"""
Join Request model definition for the SakanMatch platform.

Establishes the relationship between a seeker and a listing.
Request lifecycle (simplified flow):
  pending -> accepted (host approved, accepted_count incremented immediately)
  pending -> rejected (host rejected)
  pending/accepted -> cancelled (auto-cancelled when seeker accepted elsewhere,
                                 or listing reached full capacity)
"""

from django.db import models
from django.conf import settings
from listings.models import Listing


class JoinRequest(models.Model):
    """
    Represents a join request submitted by a seeker for a shared housing listing.

    Attributes:
        seeker: The seeker user who submitted the request.
        listing: The target listing being applied to.
        status: Current request state (pending/accepted/rejected/cancelled).
        created_at: Timestamp of request submission.
        updated_at: Timestamp of the most recent status update.

    Status flow:
        - pending: Initial state, awaiting host decision.
        - accepted: Host approved (accepted_count incremented immediately).
        - rejected: Host rejected the request.
        - cancelled: System auto-cancelled (seeker accepted elsewhere,
                     or listing became full).

    Constraints:
        A unique_together constraint prevents duplicate requests
        from the same seeker to the same listing.
    """

    STATUS_CHOICES = (
        ('pending', 'قيد الانتظار'),
        ('accepted', 'مقبول'),
        ('rejected', 'مرفوض'),
        ('cancelled', 'ملغي'),
    )

    seeker = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='join_requests',
        verbose_name='الباحث',
    )
    listing = models.ForeignKey(
        Listing,
        on_delete=models.CASCADE,
        related_name='requests',
        verbose_name='الإعلان',
    )
    status = models.CharField(
        max_length=15, choices=STATUS_CHOICES, default='pending', verbose_name='الحالة'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('seeker', 'listing')
        ordering = ['-created_at']
        verbose_name = 'طلب انضمام'
        verbose_name_plural = 'طلبات الانضمام'

    def __str__(self):
        return f"طلب {self.seeker.username} للإعلان {self.listing.title} ({self.get_status_display()})"
