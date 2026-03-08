"""
Form definitions for the Listings application.

Contains:
- ListingForm: Model form for creating/editing a listing, with field restrictions based on user role.
- ListingFilterForm: Filter form for browsing listings by city and listing type.
"""

from django import forms
from .models import Listing
from profiles.models import SAUDI_CITY_CHOICES


class ListingForm(forms.ModelForm):
    """
    Model form for creating a new housing listing.

    Restricts the listing_type choices based on the authenticated user's role:
    - resident_host: limited to 'roommate_needed' only.
    - property_owner: limited to 'full_unit' only.
    """

    class Meta:
        model = Listing
        fields = ['listing_type', 'title', 'description', 'city', 'location', 'price', 'capacity', 'image']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'city': forms.Select(attrs={'class': 'form-select'}),
            'image': forms.ClearableFileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super(ListingForm, self).__init__(*args, **kwargs)

        # Restrict listing type choices based on user role
        if self.user:
            if self.user.role == 'resident_host':
                self.fields['listing_type'].choices = [
                    ('roommate_needed', 'مطلوب شريك سكن (غرفة/سرير)')
                ]
                self.fields['listing_type'].initial = 'roommate_needed'
            elif self.user.role == 'property_owner':
                self.fields['listing_type'].choices = [
                    ('full_unit', 'وحدة سكنية كاملة')
                ]
                self.fields['listing_type'].initial = 'full_unit'


class ListingFilterForm(forms.Form):
    """
    Filter form used on the listing browse page.

    Provides filtering by:
    - city: Target city for the listing.
    - listing_type: Type of listing (roommate needed / full unit).
    """

    city = forms.ChoiceField(
        label='المدينة',
        choices=[('', 'جميع المدن')] + list(SAUDI_CITY_CHOICES),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    listing_type = forms.ChoiceField(
        label='نوع الإعلان',
        choices=[
            ('', 'الكل'),
            ('roommate_needed', 'مطلوب شريك سكن'),
            ('full_unit', 'وحدة سكنية كاملة'),
        ],
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
