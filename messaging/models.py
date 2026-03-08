"""
Messaging Application Models.

Contains the following models:
- Thread: A group conversation associated with a listing. Created only
  when the listing reaches full capacity.
- Message: An individual message within a thread. Content is processed
  through the Contact Masking Filter before being persisted.
"""

from django.db import models
from django.conf import settings
from listings.models import Listing


class Thread(models.Model):
    """
    Group conversation model.

    Attributes:
        listing: The associated listing (OneToOne - one thread per listing).
        participants: Thread members (the host plus all accepted seekers).
        created_at: Timestamp of thread creation.
        updated_at: Timestamp of the most recent activity.

    Business rule: A thread is created only when the listing reaches full
    capacity (status='full').
    """

    listing = models.OneToOneField(
        Listing, on_delete=models.CASCADE, related_name='thread', verbose_name='الإعلان'
    )
    participants = models.ManyToManyField(
        settings.AUTH_USER_MODEL, related_name='threads', verbose_name='المشاركون'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'محادثة'
        verbose_name_plural = 'المحادثات'

    def __str__(self):
        return f"محادثة: {self.listing.title}"


class Message(models.Model):
    """
    Individual message within a conversation thread.

    Attributes:
        thread: The parent thread this message belongs to.
        sender: The user who authored the message.
        content: Message body (filtered through the Contact Masking Filter).
        timestamp: Date and time the message was sent.

    Business rule: The Contact Masking Filter masks phone numbers, email
    addresses, and external URLs before the message is stored.
    """

    thread = models.ForeignKey(
        Thread, on_delete=models.CASCADE, related_name='messages', verbose_name='المحادثة'
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='sent_messages', verbose_name='المُرسِل'
    )
    content = models.TextField(verbose_name='المحتوى')
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['timestamp']
        verbose_name = 'رسالة'
        verbose_name_plural = 'الرسائل'

    def __str__(self):
        return f"رسالة من {self.sender.username} في {self.timestamp}"
