import uuid
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.db import models
from phonenumber_field.modelfields import PhoneNumberField


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError("L'email est obligatoire")
        email = self.normalize_email(email)
        user  = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault('is_staff',     True)
        extra.setdefault('is_superuser', True)
        extra.setdefault('role',         User.ADMIN)
        return self.create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    # ── Rôles ───────────────────────────────────────────────────────
    ADMIN       = 'admin'
    COMMERCIAL  = 'commercial'
    TECHNICIEN  = 'technicien'
    COMPTABLE   = 'comptable'
    SUPPORT     = 'support'
    SUPERVISEUR = 'superviseur'
    CLIENT      = 'client'

    ROLE_CHOICES = [
        (ADMIN,       'Administrateur'),
        (COMMERCIAL,  'Commercial'),
        (TECHNICIEN,  'Technicien'),
        (COMPTABLE,   'Comptable'),
        (SUPPORT,     'Support / Helpdesk'),
        (SUPERVISEUR, 'Superviseur'),
        (CLIENT,      'Client (portail)'),
    ]

    id         = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email      = models.EmailField(unique=True)
    first_name = models.CharField(max_length=100)
    last_name  = models.CharField(max_length=100)
    phone      = PhoneNumberField(blank=True, region='CI')
    role       = models.CharField(max_length=20, choices=ROLE_CHOICES, default=COMMERCIAL)
    client     = models.OneToOneField('clients.Client', on_delete=models.SET_NULL, null=True, blank=True, related_name='portal_user')
    avatar     = models.ImageField(upload_to='avatars/', blank=True, null=True)
    signature  = models.ImageField(upload_to='signatures/', blank=True, null=True)
    is_active  = models.BooleanField(default=True)
    is_staff   = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD  = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    class Meta:
        verbose_name        = 'Utilisateur'
        verbose_name_plural = 'Utilisateurs'
        ordering            = ['last_name', 'first_name']

    def __str__(self):
        return f"{self.full_name} ({self.get_role_display()})"

    @property
    def full_name(self):
        if self.role == self.CLIENT and self.client:
            return self.client.raison_sociale
        return f"{self.first_name} {self.last_name}".strip()

    # ── Raccourcis de rôle ──────────────────────────────────────────
    @property
    def is_admin(self):       return self.role == self.ADMIN
    @property
    def is_commercial(self):  return self.role == self.COMMERCIAL
    @property
    def is_technicien(self):  return self.role == self.TECHNICIEN
    @property
    def is_comptable(self):   return self.role == self.COMPTABLE
    @property
    def is_superviseur(self): return self.role == self.SUPERVISEUR
    @property
    def is_client_user(self): return self.role == self.CLIENT
