"""
Management command: seed_data

Populates the SakanMatch database with comprehensive test data covering
every user role, listing status, join request status, and messaging scenario.

Usage:
    python manage.py seed_data

Behavior:
    1. Deletes ALL existing data (users, profiles, questionnaires, listings,
       join requests, threads, messages, criteria, choices, reports).
    2. Re-creates QuestionnaireCriterion and CriterionChoice records
       (matching the data migration 0005_populate_initial_criteria).
    3. Creates an admin superuser and test users for every role and gender.
    4. Creates listings in every status for both listing types.
    5. Creates join requests in every status (pending, accepted, rejected, cancelled).
    6. Creates messaging threads with sample messages for full listings.
    7. Creates sample Report records (auto-generated and manual).

All passwords are set to 'Test1234!' for easy manual testing.
"""

from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model

from profiles.models import (
    UserProfile,
    LifestyleQuestionnaire,
    QuestionnaireCriterion,
    CriterionChoice,
)
from listings.models import Listing
from join_requests.models import JoinRequest
from messaging.models import Thread, Message
from core.models import Report

User = get_user_model()

# Default password for all seed users
DEFAULT_PASSWORD = 'Test1234!'


# ============================================================
# QuestionnaireCriterion + CriterionChoice seed data
# (mirrors profiles/migrations/0005_populate_initial_criteria)
# ============================================================
CRITERIA_DATA = [
    {
        'field_name': 'smoking_preference',
        'label': 'التدخين',
        'weight': 20,
        'order': 1,
        'choices': [
            (1, 'مدخن', 1),
            (2, 'أفضل السكن مع مدخنين', 2),
            (3, 'لا أمانع', 3),
            (4, 'أفضل السكن مع غير مدخنين', 4),
            (5, 'لا أقبل التدخين إطلاقاً', 5),
        ],
    },
    {
        'field_name': 'sleeping_habit',
        'label': 'عادات النوم',
        'weight': 15,
        'order': 2,
        'choices': [
            (1, 'كائن ليلي جداً', 1),
            (2, 'أسهر غالباً', 2),
            (3, 'مرن', 3),
            (4, 'أنام مبكراً غالباً', 4),
            (5, 'أنام مبكراً جداً', 5),
        ],
    },
    {
        'field_name': 'cleanliness_level',
        'label': 'مستوى النظافة',
        'weight': 15,
        'order': 3,
        'choices': [
            (1, 'مسترخي جداً', 1),
            (2, 'متساهل نوعاً ما', 2),
            (3, 'معتدل', 3),
            (4, 'مرتب وأهتم بالنظافة', 4),
            (5, 'دقيق جداً في النظافة', 5),
        ],
    },
    {
        'field_name': 'social_activity',
        'label': 'النشاط الاجتماعي',
        'weight': 20,
        'order': 4,
        'choices': [
            (1, 'انطوائي جداً', 1),
            (2, 'هادئ', 2),
            (3, 'معتدل', 3),
            (4, 'اجتماعي', 4),
            (5, 'اجتماعي جداً وأحب الضيوف', 5),
        ],
    },
]


# ============================================================
# User definitions (role, gender, questionnaire, profile)
# ============================================================
# Questionnaire values: (smoking, sleeping, cleanliness, social, budget_min, budget_max)
# Compatible profile:   (3, 3, 3, 3, 1000, 3000) — moderate everything
# Incompatible profile: (1, 1, 1, 1, 8000, 10000) — extreme opposite + no budget overlap

USERS_DATA = [
    # ---------- Male Resident Hosts ----------
    {
        'username': 'host_m1',
        'first_name': 'عبدالله',
        'last_name': 'الشمري',
        'email': 'host_m1@example.com',
        'role': 'resident_host',
        'gender': 'male',
        'questionnaire': (3, 3, 4, 3, 1500, 3000),
        'city': 'riyadh',
        'bio': 'مستضيف في الرياض، أبحث عن شريك سكن مناسب.',
    },
    {
        'username': 'host_m2',
        'first_name': 'فهد',
        'last_name': 'القحطاني',
        'email': 'host_m2@example.com',
        'role': 'resident_host',
        'gender': 'male',
        'questionnaire': (4, 4, 4, 4, 2000, 4000),
        'city': 'jeddah',
        'bio': 'مستضيف في جدة، أحب النظام والترتيب.',
    },
    # ---------- Female Resident Hosts ----------
    {
        'username': 'host_f1',
        'first_name': 'نورة',
        'last_name': 'العتيبي',
        'email': 'host_f1@example.com',
        'role': 'resident_host',
        'gender': 'female',
        'questionnaire': (5, 4, 5, 3, 1500, 3500),
        'city': 'riyadh',
        'bio': 'مستضيفة في الرياض، أفضل بيئة هادئة ونظيفة.',
    },
    {
        'username': 'host_f2',
        'first_name': 'سارة',
        'last_name': 'الدوسري',
        'email': 'host_f2@example.com',
        'role': 'resident_host',
        'gender': 'female',
        'questionnaire': (3, 3, 3, 4, 1000, 2500),
        'city': 'dammam',
        'bio': 'مستضيفة في الدمام، اجتماعية ومرنة.',
    },
    # ---------- Male Property Owners (no questionnaire) ----------
    {
        'username': 'owner_m1',
        'first_name': 'محمد',
        'last_name': 'السبيعي',
        'email': 'owner_m1@example.com',
        'role': 'property_owner',
        'gender': 'male',
        'questionnaire': None,
        'city': 'riyadh',
        'bio': 'مالك عقار في الرياض، لدي عدة شقق متاحة.',
    },
    {
        'username': 'owner_m2',
        'first_name': 'خالد',
        'last_name': 'الحربي',
        'email': 'owner_m2@example.com',
        'role': 'property_owner',
        'gender': 'male',
        'questionnaire': None,
        'city': 'jeddah',
        'bio': 'مالك عقار في جدة.',
    },
    # ---------- Female Property Owners (no questionnaire) ----------
    {
        'username': 'owner_f1',
        'first_name': 'منيرة',
        'last_name': 'العنزي',
        'email': 'owner_f1@example.com',
        'role': 'property_owner',
        'gender': 'female',
        'questionnaire': None,
        'city': 'riyadh',
        'bio': 'مالكة عقار في الرياض.',
    },
    # ---------- Male Seekers (compatible) ----------
    {
        'username': 'seeker_m1',
        'first_name': 'سعود',
        'last_name': 'المطيري',
        'email': 'seeker_m1@example.com',
        'role': 'seeker',
        'gender': 'male',
        'questionnaire': (3, 3, 3, 3, 1500, 3000),
        'city': 'riyadh',
        'bio': 'باحث عن سكن في الرياض، شخص هادئ ومرتب.',
    },
    {
        'username': 'seeker_m2',
        'first_name': 'تركي',
        'last_name': 'الغامدي',
        'email': 'seeker_m2@example.com',
        'role': 'seeker',
        'gender': 'male',
        'questionnaire': (4, 3, 4, 3, 2000, 3500),
        'city': 'riyadh',
        'bio': 'طالب جامعي يبحث عن سكن مشترك.',
    },
    {
        'username': 'seeker_m3',
        'first_name': 'ماجد',
        'last_name': 'الزهراني',
        'email': 'seeker_m3@example.com',
        'role': 'seeker',
        'gender': 'male',
        'questionnaire': (3, 4, 3, 4, 1000, 2500),
        'city': 'jeddah',
        'bio': 'أبحث عن شريك سكن في جدة.',
    },
    {
        'username': 'seeker_m4',
        'first_name': 'ياسر',
        'last_name': 'العسيري',
        'email': 'seeker_m4@example.com',
        'role': 'seeker',
        'gender': 'male',
        'questionnaire': (4, 4, 5, 3, 2000, 4000),
        'city': 'riyadh',
        'bio': 'أفضل السكن مع أشخاص مرتبين وملتزمين.',
    },
    # ---------- Male Seekers (incompatible — extreme values) ----------
    {
        'username': 'seeker_m_inc1',
        'first_name': 'بدر',
        'last_name': 'الرشيدي',
        'email': 'seeker_m_inc1@example.com',
        'role': 'seeker',
        'gender': 'male',
        'questionnaire': (1, 1, 1, 1, 8000, 10000),
        'city': 'riyadh',
        'bio': 'باحث عن سكن بميزانية مرتفعة.',
    },
    {
        'username': 'seeker_m_inc2',
        'first_name': 'نايف',
        'last_name': 'الشهراني',
        'email': 'seeker_m_inc2@example.com',
        'role': 'seeker',
        'gender': 'male',
        'questionnaire': (1, 1, 1, 5, 9000, 12000),
        'city': 'jeddah',
        'bio': 'أبحث عن سكن فاخر.',
    },
    # ---------- Female Seekers (compatible) ----------
    {
        'username': 'seeker_f1',
        'first_name': 'هند',
        'last_name': 'الخالدي',
        'email': 'seeker_f1@example.com',
        'role': 'seeker',
        'gender': 'female',
        'questionnaire': (4, 4, 4, 3, 1500, 3000),
        'city': 'riyadh',
        'bio': 'باحثة عن سكن في الرياض.',
    },
    {
        'username': 'seeker_f2',
        'first_name': 'لمى',
        'last_name': 'الحازمي',
        'email': 'seeker_f2@example.com',
        'role': 'seeker',
        'gender': 'female',
        'questionnaire': (5, 3, 5, 3, 1000, 2500),
        'city': 'riyadh',
        'bio': 'طالبة تبحث عن شريكة سكن.',
    },
    {
        'username': 'seeker_f3',
        'first_name': 'ريم',
        'last_name': 'السالم',
        'email': 'seeker_f3@example.com',
        'role': 'seeker',
        'gender': 'female',
        'questionnaire': (3, 3, 4, 4, 1500, 3500),
        'city': 'dammam',
        'bio': 'أبحث عن سكن مشترك في الدمام.',
    },
    # ---------- Female Seekers (incompatible — extreme values) ----------
    {
        'username': 'seeker_f_inc1',
        'first_name': 'غادة',
        'last_name': 'المالكي',
        'email': 'seeker_f_inc1@example.com',
        'role': 'seeker',
        'gender': 'female',
        'questionnaire': (1, 1, 1, 1, 8000, 10000),
        'city': 'riyadh',
        'bio': 'باحثة عن سكن بميزانية مرتفعة.',
    },
]


# ============================================================
# Listing definitions
# ============================================================
# Each listing references its owner by username.
# Listings that need manual status overrides have 'force_status' set.
# 'process' describes what join requests / threads to create after.

LISTINGS_DATA = [
    # --- Male roommate_needed listings (various statuses) ---
    {
        'owner': 'host_m1',
        'listing_type': 'roommate_needed',
        'title': 'غرفة مشتركة في حي النرجس - الرياض',
        'description': 'غرفة مشتركة في شقة مفروشة بالكامل في حي النرجس، قريبة من جامعة الإمام.',
        'location': 'حي النرجس',
        'city': 'riyadh',
        'price': '1800.00',
        'capacity': 2,
        'force_status': 'active',
        'tag': 'rm_m_active',
    },
    {
        'owner': 'host_m1',
        'listing_type': 'roommate_needed',
        'title': 'سرير في غرفة مشتركة - الرياض',
        'description': 'سرير متاح في غرفة مشتركة مع طالب جامعي.',
        'location': 'حي الملقا',
        'city': 'riyadh',
        'price': '1200.00',
        'capacity': 1,
        'force_status': 'pending_review',
        'tag': 'rm_m_pending_review',
    },
    {
        'owner': 'host_m2',
        'listing_type': 'roommate_needed',
        'title': 'غرفة خاصة في شقة بجدة',
        'description': 'غرفة خاصة في شقة مفروشة في حي الروضة بجدة.',
        'location': 'حي الروضة',
        'city': 'jeddah',
        'price': '2500.00',
        'capacity': 2,
        'force_status': 'active',
        'tag': 'rm_m_active_jeddah',
    },
    {
        'owner': 'host_m2',
        'listing_type': 'roommate_needed',
        'title': 'غرفة مغلقة - جدة',
        'description': 'هذا الإعلان تم إغلاقه من قبل المستضيف.',
        'location': 'حي الحمراء',
        'city': 'jeddah',
        'price': '2000.00',
        'capacity': 1,
        'force_status': 'closed',
        'tag': 'rm_m_closed',
    },
    {
        'owner': 'host_m1',
        'listing_type': 'roommate_needed',
        'title': 'إعلان مرفوض - الرياض',
        'description': 'تم رفض هذا الإعلان من قبل الإدارة لعدم استيفاء الشروط.',
        'location': 'حي العليا',
        'city': 'riyadh',
        'price': '1500.00',
        'capacity': 1,
        'force_status': 'rejected',
        'tag': 'rm_m_rejected',
    },
    {
        'owner': 'host_m1',
        'listing_type': 'roommate_needed',
        'title': 'غرفة بانتظار الدفع - الرياض',
        'description': 'تمت الموافقة على هذا الإعلان وبانتظار إتمام الدفع.',
        'location': 'حي الياسمين',
        'city': 'riyadh',
        'price': '1600.00',
        'capacity': 1,
        'force_status': 'pending_payment',
        'tag': 'rm_m_pending_payment',
    },
    # --- Male full_unit listings ---
    {
        'owner': 'owner_m1',
        'listing_type': 'full_unit',
        'title': 'شقة كاملة في حي الملقا - الرياض',
        'description': 'شقة مكونة من 3 غرف نوم وصالة، قريبة من المترو.',
        'location': 'حي الملقا',
        'city': 'riyadh',
        'price': '3500.00',
        'capacity': 3,
        'force_status': 'active',
        'tag': 'fu_m_active',
    },
    {
        'owner': 'owner_m2',
        'listing_type': 'full_unit',
        'title': 'شقة فاخرة في جدة',
        'description': 'شقة فاخرة مفروشة بالكامل في حي الشاطئ.',
        'location': 'حي الشاطئ',
        'city': 'jeddah',
        'price': '5000.00',
        'capacity': 2,
        'force_status': 'active',
        'tag': 'fu_m_active_jeddah',
    },
    {
        'owner': 'owner_m1',
        'listing_type': 'full_unit',
        'title': 'شقة بانتظار المراجعة',
        'description': 'شقة جديدة بانتظار مراجعة الإدارة.',
        'location': 'حي العقيق',
        'city': 'riyadh',
        'price': '4000.00',
        'capacity': 2,
        'force_status': 'pending_review',
        'tag': 'fu_m_pending_review',
    },
    # --- Female roommate_needed listings ---
    {
        'owner': 'host_f1',
        'listing_type': 'roommate_needed',
        'title': 'غرفة للطالبات في الرياض',
        'description': 'غرفة مشتركة مخصصة للطالبات بالقرب من جامعة الأميرة نورة.',
        'location': 'حي النرجس',
        'city': 'riyadh',
        'price': '1500.00',
        'capacity': 2,
        'force_status': 'active',
        'tag': 'rm_f_active',
    },
    {
        'owner': 'host_f2',
        'listing_type': 'roommate_needed',
        'title': 'غرفة مشتركة في الدمام للبنات',
        'description': 'غرفة متاحة في شقة نسائية بالدمام.',
        'location': 'حي الفيصلية',
        'city': 'dammam',
        'price': '1300.00',
        'capacity': 2,
        'force_status': 'active',
        'tag': 'rm_f_active_dammam',
    },
    # --- Female full_unit listings ---
    {
        'owner': 'owner_f1',
        'listing_type': 'full_unit',
        'title': 'شقة نسائية كاملة في الرياض',
        'description': 'شقة مكونة من غرفتين نوم مخصصة للبنات.',
        'location': 'حي الورود',
        'city': 'riyadh',
        'price': '2800.00',
        'capacity': 2,
        'force_status': 'active',
        'tag': 'fu_f_active',
    },
    # --- FULL listings (capacity reached, will have threads) ---
    {
        'owner': 'host_m1',
        'listing_type': 'roommate_needed',
        'title': 'غرفة مكتملة - الرياض (مع محادثة)',
        'description': 'إعلان وصل للسعة القصوى وتم إنشاء محادثة جماعية.',
        'location': 'حي الصحافة',
        'city': 'riyadh',
        'price': '1700.00',
        'capacity': 1,
        'force_status': 'full',
        'accepted_count': 1,
        'tag': 'rm_m_full',
    },
    {
        'owner': 'owner_m1',
        'listing_type': 'full_unit',
        'title': 'شقة مكتملة - الرياض (مع محادثة)',
        'description': 'شقة وصلت للسعة القصوى وتم إنشاء محادثة جماعية.',
        'location': 'حي الملقا',
        'city': 'riyadh',
        'price': '3000.00',
        'capacity': 2,
        'force_status': 'full',
        'accepted_count': 2,
        'tag': 'fu_m_full',
    },
    {
        'owner': 'host_f1',
        'listing_type': 'roommate_needed',
        'title': 'غرفة مكتملة للبنات - الرياض (مع محادثة)',
        'description': 'إعلان نسائي وصل للسعة القصوى.',
        'location': 'حي الربوة',
        'city': 'riyadh',
        'price': '1400.00',
        'capacity': 1,
        'force_status': 'full',
        'accepted_count': 1,
        'tag': 'rm_f_full',
    },
]


class Command(BaseCommand):
    """
    Django management command to populate the database with comprehensive
    test data for all SakanMatch scenarios.
    """

    help = 'Seed the database with comprehensive test data for SakanMatch.'

    def handle(self, *args, **options):
        """Entry point for the management command."""
        self.stdout.write(self.style.WARNING('Deleting all existing data...'))
        self._delete_all()

        self.stdout.write('Creating questionnaire criteria and choices...')
        self._create_criteria()

        self.stdout.write('Creating users, profiles, and questionnaires...')
        users = self._create_users()

        self.stdout.write('Creating listings...')
        listings = self._create_listings(users)

        self.stdout.write('Creating join requests...')
        self._create_join_requests(users, listings)

        self.stdout.write('Creating messaging threads and messages...')
        self._create_threads_and_messages(users, listings)

        self.stdout.write('Creating sample reports...')
        self._create_reports(users)

        self.stdout.write(self.style.SUCCESS(
            '\nSeed data created successfully!\n'
            f'  Admin:  admin / {DEFAULT_PASSWORD}\n'
            f'  Users:  {User.objects.count()} total\n'
            f'  Listings: {Listing.objects.count()}\n'
            f'  Join Requests: {JoinRequest.objects.count()}\n'
            f'  Threads: {Thread.objects.count()}\n'
            f'  Messages: {Message.objects.count()}\n'
            f'  Reports: {Report.objects.count()}\n'
        ))

    # ============================================================
    # Step 1: Delete all existing data
    # ============================================================
    def _delete_all(self):
        """Remove all records from relevant tables in dependency order."""
        Message.objects.all().delete()
        Thread.objects.all().delete()
        JoinRequest.objects.all().delete()
        Listing.objects.all().delete()
        LifestyleQuestionnaire.objects.all().delete()
        UserProfile.objects.all().delete()
        Report.objects.all().delete()
        CriterionChoice.objects.all().delete()
        QuestionnaireCriterion.objects.all().delete()
        User.objects.all().delete()

    # ============================================================
    # Step 2: Create QuestionnaireCriterion + CriterionChoice
    # ============================================================
    def _create_criteria(self):
        """Recreate all questionnaire criteria and their choices."""
        for data in CRITERIA_DATA:
            criterion = QuestionnaireCriterion.objects.create(
                field_name=data['field_name'],
                label=data['label'],
                weight=data['weight'],
                order=data['order'],
            )
            for value, label, order in data['choices']:
                CriterionChoice.objects.create(
                    criterion=criterion,
                    value=value,
                    label=label,
                    is_active=True,
                    order=order,
                )

    # ============================================================
    # Step 3: Create users, profiles, and questionnaires
    # ============================================================
    def _create_users(self):
        """
        Create the admin superuser and all test users.

        Returns:
            dict: Mapping of username -> User instance.
        """
        users = {}

        # Admin superuser
        admin = User.objects.create_superuser(
            username='admin',
            email='admin@sakanmatch.com',
            password=DEFAULT_PASSWORD,
            first_name='مدير',
            last_name='النظام',
            gender='male',
        )
        users['admin'] = admin

        # Regular users
        for data in USERS_DATA:
            user = User.objects.create_user(
                username=data['username'],
                email=data['email'],
                password=DEFAULT_PASSWORD,
                first_name=data['first_name'],
                last_name=data['last_name'],
                role=data['role'],
                gender=data['gender'],
            )

            # Create UserProfile
            UserProfile.objects.create(
                user=user,
                bio=data.get('bio', ''),
                city=data.get('city', ''),
                phone_number=f'05{hash(data["username"]) % 100000000:08d}',
            )

            # Create LifestyleQuestionnaire (if applicable)
            q_data = data.get('questionnaire')
            if q_data:
                LifestyleQuestionnaire.objects.create(
                    user=user,
                    smoking_preference=q_data[0],
                    sleeping_habit=q_data[1],
                    cleanliness_level=q_data[2],
                    social_activity=q_data[3],
                    budget_min=q_data[4],
                    budget_max=q_data[5],
                )
                user.is_questionnaire_completed = True
                user.save()
            elif data['role'] == 'property_owner':
                # Property owners bypass questionnaire
                user.is_questionnaire_completed = True
                user.save()

            users[data['username']] = user

        return users

    # ============================================================
    # Step 4: Create listings
    # ============================================================
    def _create_listings(self, users):
        """
        Create all test listings and apply forced status overrides.

        Args:
            users: dict mapping username -> User instance.

        Returns:
            dict: Mapping of tag -> Listing instance.
        """
        listings = {}

        for data in LISTINGS_DATA:
            owner = users[data['owner']]

            listing = Listing(
                owner=owner,
                listing_type=data['listing_type'],
                title=data['title'],
                description=data['description'],
                location=data['location'],
                city=data['city'],
                price=data['price'],
                capacity=data['capacity'],
                gender_restriction=owner.gender,
            )

            # Use force_status to bypass save() auto-transitions
            status = data.get('force_status', 'pending_review')
            listing.status = status
            listing.accepted_count = data.get('accepted_count', 0)

            # Save with update_fields workaround: save first as pending_review,
            # then force the actual status via direct update to avoid save() logic
            listing.save()
            if status != 'pending_review' or listing.accepted_count > 0:
                Listing.objects.filter(pk=listing.pk).update(
                    status=status,
                    accepted_count=data.get('accepted_count', 0),
                )
                listing.refresh_from_db()

            listings[data['tag']] = listing

        return listings

    # ============================================================
    # Step 5: Create join requests
    # ============================================================
    def _create_join_requests(self, users, listings):
        """
        Create join requests covering every status and scenario.

        Scenarios created:
        - Active roommate listing: pending, accepted, rejected requests
        - Active full_unit listing: pending and accepted requests
        - Full roommate listing: accepted request (filled the listing)
        - Full full_unit listing: accepted requests (filled the listing)
        - Cancelled requests (auto-cancelled when listing became full or seeker accepted elsewhere)
        - Female-side requests mirroring male scenarios
        """
        # --- Male roommate active listing (rm_m_active, capacity=2) ---
        # seeker_m1: pending request
        JoinRequest.objects.create(
            seeker=users['seeker_m1'],
            listing=listings['rm_m_active'],
            status='pending',
        )
        # seeker_m2: accepted
        JoinRequest.objects.create(
            seeker=users['seeker_m2'],
            listing=listings['rm_m_active'],
            status='accepted',
        )
        # seeker_m_inc1: rejected (incompatible)
        JoinRequest.objects.create(
            seeker=users['seeker_m_inc1'],
            listing=listings['rm_m_active'],
            status='rejected',
        )

        # --- Male roommate active listing jeddah (rm_m_active_jeddah, capacity=2) ---
        # seeker_m3: pending request
        JoinRequest.objects.create(
            seeker=users['seeker_m3'],
            listing=listings['rm_m_active_jeddah'],
            status='pending',
        )
        # seeker_m_inc2: rejected
        JoinRequest.objects.create(
            seeker=users['seeker_m_inc2'],
            listing=listings['rm_m_active_jeddah'],
            status='rejected',
        )

        # --- Male full_unit active listing (fu_m_active, capacity=3) ---
        # seeker_m1: pending
        JoinRequest.objects.create(
            seeker=users['seeker_m1'],
            listing=listings['fu_m_active'],
            status='pending',
        )
        # seeker_m3: accepted
        JoinRequest.objects.create(
            seeker=users['seeker_m3'],
            listing=listings['fu_m_active'],
            status='accepted',
        )
        # seeker_m4: pending
        JoinRequest.objects.create(
            seeker=users['seeker_m4'],
            listing=listings['fu_m_active'],
            status='pending',
        )

        # --- Male full_unit active jeddah (fu_m_active_jeddah, capacity=2) ---
        # seeker_m3: pending
        JoinRequest.objects.create(
            seeker=users['seeker_m3'],
            listing=listings['fu_m_active_jeddah'],
            status='pending',
        )

        # --- Male roommate FULL listing (rm_m_full, capacity=1) ---
        # seeker_m1: accepted (this filled the listing)
        JoinRequest.objects.create(
            seeker=users['seeker_m1'],
            listing=listings['rm_m_full'],
            status='accepted',
        )
        # seeker_m2: cancelled (auto-cancelled when listing became full)
        JoinRequest.objects.create(
            seeker=users['seeker_m2'],
            listing=listings['rm_m_full'],
            status='cancelled',
        )

        # --- Male full_unit FULL listing (fu_m_full, capacity=2) ---
        # seeker_m1: accepted
        JoinRequest.objects.create(
            seeker=users['seeker_m1'],
            listing=listings['fu_m_full'],
            status='accepted',
        )
        # seeker_m2: accepted
        JoinRequest.objects.create(
            seeker=users['seeker_m2'],
            listing=listings['fu_m_full'],
            status='accepted',
        )
        # seeker_m3: cancelled (auto-cancelled when listing became full)
        JoinRequest.objects.create(
            seeker=users['seeker_m3'],
            listing=listings['fu_m_full'],
            status='cancelled',
        )

        # --- Female roommate active listing (rm_f_active, capacity=2) ---
        # seeker_f1: pending
        JoinRequest.objects.create(
            seeker=users['seeker_f1'],
            listing=listings['rm_f_active'],
            status='pending',
        )
        # seeker_f2: accepted
        JoinRequest.objects.create(
            seeker=users['seeker_f2'],
            listing=listings['rm_f_active'],
            status='accepted',
        )
        # seeker_f_inc1: rejected
        JoinRequest.objects.create(
            seeker=users['seeker_f_inc1'],
            listing=listings['rm_f_active'],
            status='rejected',
        )

        # --- Female roommate active dammam (rm_f_active_dammam, capacity=2) ---
        # seeker_f3: pending
        JoinRequest.objects.create(
            seeker=users['seeker_f3'],
            listing=listings['rm_f_active_dammam'],
            status='pending',
        )

        # --- Female full_unit active (fu_f_active, capacity=2) ---
        # seeker_f1: pending
        JoinRequest.objects.create(
            seeker=users['seeker_f1'],
            listing=listings['fu_f_active'],
            status='pending',
        )
        # seeker_f3: pending
        JoinRequest.objects.create(
            seeker=users['seeker_f3'],
            listing=listings['fu_f_active'],
            status='pending',
        )

        # --- Female roommate FULL listing (rm_f_full, capacity=1) ---
        # seeker_f1: accepted (this filled the listing)
        JoinRequest.objects.create(
            seeker=users['seeker_f1'],
            listing=listings['rm_f_full'],
            status='accepted',
        )
        # seeker_f2: cancelled (auto-cancelled when listing became full)
        JoinRequest.objects.create(
            seeker=users['seeker_f2'],
            listing=listings['rm_f_full'],
            status='cancelled',
        )

    # ============================================================
    # Step 6: Create messaging threads and messages for full listings
    # ============================================================
    def _create_threads_and_messages(self, users, listings):
        """
        Create group messaging threads for full listings and populate
        them with sample messages.
        """
        # --- Male roommate full listing thread (rm_m_full) ---
        thread_rm_m = Thread.objects.create(listing=listings['rm_m_full'])
        thread_rm_m.participants.add(
            users['host_m1'],   # listing owner
            users['seeker_m1'],  # accepted seeker
        )
        Message.objects.create(
            thread=thread_rm_m,
            sender=users['host_m1'],
            content='أهلاً وسهلاً! مرحباً بك في السكن. متى تقدر تنتقل؟',
        )
        Message.objects.create(
            thread=thread_rm_m,
            sender=users['seeker_m1'],
            content='شكراً! إن شاء الله نهاية هذا الأسبوع.',
        )
        Message.objects.create(
            thread=thread_rm_m,
            sender=users['host_m1'],
            content='تمام، بكلمك على التفاصيل. رقمي 0555555555',
        )
        Message.objects.create(
            thread=thread_rm_m,
            sender=users['seeker_m1'],
            content='تواصل معي على example@email.com',
        )

        # --- Male full_unit full listing thread (fu_m_full) ---
        thread_fu_m = Thread.objects.create(listing=listings['fu_m_full'])
        thread_fu_m.participants.add(
            users['owner_m1'],   # listing owner
            users['seeker_m1'],  # accepted seeker 1
            users['seeker_m2'],  # accepted seeker 2
        )
        Message.objects.create(
            thread=thread_fu_m,
            sender=users['owner_m1'],
            content='مرحباً بكم في الشقة! المفتاح جاهز للاستلام.',
        )
        Message.objects.create(
            thread=thread_fu_m,
            sender=users['seeker_m1'],
            content='شكراً أستاذ محمد، متى نقدر نستلم؟',
        )
        Message.objects.create(
            thread=thread_fu_m,
            sender=users['seeker_m2'],
            content='أنا جاهز أي وقت هذا الأسبوع.',
        )
        Message.objects.create(
            thread=thread_fu_m,
            sender=users['owner_m1'],
            content='بكره الساعة ٥ مناسب؟ العنوان: حي الملقا، شارع الأمير سلطان.',
        )
        Message.objects.create(
            thread=thread_fu_m,
            sender=users['seeker_m1'],
            content='تمام، نشوفك بكره إن شاء الله. تواصلوا معي على https://wa.me/966555555555',
        )

        # --- Female roommate full listing thread (rm_f_full) ---
        thread_rm_f = Thread.objects.create(listing=listings['rm_f_full'])
        thread_rm_f.participants.add(
            users['host_f1'],   # listing owner
            users['seeker_f1'],  # accepted seeker
        )
        Message.objects.create(
            thread=thread_rm_f,
            sender=users['host_f1'],
            content='هلا والله! أهلاً فيك يا هند. الغرفة جاهزة لك.',
        )
        Message.objects.create(
            thread=thread_rm_f,
            sender=users['seeker_f1'],
            content='الله يسلمك، متحمسة! متى أقدر أنتقل؟',
        )
        Message.objects.create(
            thread=thread_rm_f,
            sender=users['host_f1'],
            content='أي وقت يناسبك من بكره. كلميني على 0544444444.',
        )

    # ============================================================
    # Step 7: Create sample reports
    # ============================================================
    def _create_reports(self, users):
        """
        Create sample Report records for admin panel demonstration.

        Includes both auto-generated (contact violation) and manual report types.
        """
        # Auto-generated contact violation report
        Report.objects.create(
            reported_user=users['seeker_m1'],
            report_type='auto_contact_violation',
            reason=(
                'محاولة مشاركة بيانات تواصل شخصية في المحادثة. '
                'المحادثة: غرفة مكتملة - الرياض (مع محادثة)'
            ),
            blocked_content='تواصل معي على 0555555555',
            status='pending',
        )

        # Another auto-generated report (already reviewed)
        Report.objects.create(
            reported_user=users['seeker_m1'],
            report_type='auto_contact_violation',
            reason=(
                'محاولة مشاركة بريد إلكتروني في المحادثة. '
                'المحادثة: غرفة مكتملة - الرياض (مع محادثة)'
            ),
            blocked_content='تواصل معي على example@email.com',
            status='reviewed',
            admin_notes='تم التنبيه للمستخدم.',
        )

        # Inappropriate content report (pending)
        Report.objects.create(
            reported_user=users['seeker_m_inc1'],
            report_type='inappropriate_content',
            reason='محتوى غير لائق في وصف الملف الشخصي.',
            status='pending',
        )

        # Suspicious listing report (dismissed)
        Report.objects.create(
            reported_user=users['owner_m2'],
            report_type='suspicious_listing',
            reason='إعلان يبدو مشبوهاً، السعر منخفض جداً مقارنة بالمنطقة.',
            status='dismissed',
            admin_notes='تم التحقق من الإعلان، المالك موثوق.',
        )

        # URL sharing attempt (pending)
        Report.objects.create(
            reported_user=users['seeker_f1'],
            report_type='auto_contact_violation',
            reason=(
                'محاولة مشاركة رابط في المحادثة. '
                'المحادثة: غرفة مكتملة للبنات - الرياض (مع محادثة)'
            ),
            blocked_content='تواصلوا معي على https://wa.me/966544444444',
            status='pending',
        )
