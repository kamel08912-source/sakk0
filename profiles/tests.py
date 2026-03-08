from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from .models import LifestyleQuestionnaire, QuestionnaireCriterion, CriterionChoice

User = get_user_model()

class GatekeeperMiddlewareTests(TestCase):
    def setUp(self):
        self.client = Client()
        
        # User who requires gatekeeper but has NOT completed the questionnaire
        self.seeker = User.objects.create_user(
            username='seeker', 
            password='Password123!', 
            role='seeker', 
            gender='male'
        )
        
        # User who requires gatekeeper and HAS completed the questionnaire
        self.resident_host = User.objects.create_user(
            username='resident_host', 
            password='Password123!', 
            role='resident_host', 
            gender='female',
            is_questionnaire_completed=True
        )
        LifestyleQuestionnaire.objects.create(user=self.resident_host)
        
        # User who does NOT require gatekeeper
        self.property_owner = User.objects.create_user(
            username='property_owner', 
            password='Password123!', 
            role='property_owner', 
            gender='male'
        )

    def test_seeker_redirected_to_questionnaire(self):
        self.client.login(username='seeker', password='Password123!')
        response = self.client.get(reverse('listings:list'))
        self.assertRedirects(response, reverse('profiles:questionnaire'))

    def test_seeker_can_access_questionnaire_and_logout(self):
        self.client.login(username='seeker', password='Password123!')
        response = self.client.get(reverse('profiles:questionnaire'))
        self.assertEqual(response.status_code, 200)
        
        # Check logout access allowed
        response_logout = self.client.post(reverse('accounts:logout'))
        self.assertRedirects(response_logout, reverse('core:landing'))

    def test_property_owner_redirected_to_my_listings(self):
        """Property owner is redirected to My Listings when attempting to browse listings."""
        self.client.login(username='property_owner', password='Password123!')
        response = self.client.get(reverse('listings:list'))
        self.assertRedirects(response, reverse('listings:my_listings'))

    def test_completed_questionnaire_user_redirected_to_my_listings(self):
        """Resident host with a completed questionnaire is redirected to My Listings when browsing."""
        self.client.login(username='resident_host', password='Password123!')
        response = self.client.get(reverse('listings:list'))
        self.assertRedirects(response, reverse('listings:my_listings'))

class QuestionnaireFormTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username='testuser', 
            password='Password123!', 
            role='seeker', 
            gender='male'
        )
        self.client.login(username='testuser', password='Password123!')

        # Create dynamic criteria so the form can generate fields
        criteria_data = [
            ('smoking_preference', 'التدخين', 20, 1),
            ('sleeping_habit', 'عادات النوم', 15, 2),
            ('cleanliness_level', 'مستوى النظافة', 15, 3),
            ('social_activity', 'النشاط الاجتماعي', 20, 4),
        ]
        for field_name, label, weight, order in criteria_data:
            criterion, _ = QuestionnaireCriterion.objects.get_or_create(
                field_name=field_name,
                defaults={'label': label, 'weight': weight, 'order': order},
            )
            # Ensure each criterion has choices
            if not criterion.choices.exists():
                for val in range(1, 6):
                    CriterionChoice.objects.create(
                        criterion=criterion, value=val, label=f'خيار {val}', order=val,
                    )

    def test_form_submission_success(self):
        response = self.client.post(reverse('profiles:questionnaire'), {
            'criterion_smoking_preference': 3,
            'criterion_sleeping_habit': 2,
            'criterion_cleanliness_level': 4,
            'criterion_social_activity': 5,
            'budget_min': 500,
            'budget_max': 1500,
        })
        self.assertRedirects(response, reverse('profiles:view_profile'), fetch_redirect_response=False)
        
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_questionnaire_completed)
        self.assertTrue(hasattr(self.user, 'questionnaire'))
        self.assertEqual(self.user.questionnaire.budget_max, 1500)
