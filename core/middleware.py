"""
Gatekeeper Middleware.

Prevents seekers and resident hosts from browsing the platform before
completing the lifestyle questionnaire. The following paths are exempt
from this restriction:
- The questionnaire page itself.
- The logout endpoint.
- Profile pages (view and edit).
- The Django admin panel.
- Static and media file paths.
"""

from django.shortcuts import redirect
from django.urls import reverse


class GatekeeperMiddleware:
    """Enforce questionnaire completion before allowing platform browsing."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            # Check whether the user is required to complete the questionnaire
            if request.user.is_gatekeeper_required and not request.user.is_questionnaire_completed:
                allowed_paths = [
                    reverse('profiles:questionnaire'),
                    reverse('accounts:logout'),
                    '/admin/',
                ]

                # Allow profile pages and other exempt path prefixes
                allowed_prefixes = [
                    '/profiles/',
                    '/static/',
                    '/media/',
                    '/admin/',
                ]

                # Grant access if the path matches exactly or starts with an allowed prefix
                path_allowed = (
                    any(request.path == path for path in allowed_paths) or
                    any(request.path.startswith(prefix) for prefix in allowed_prefixes)
                )

                if not path_allowed:
                    return redirect('profiles:questionnaire')

        response = self.get_response(request)
        return response
