"""
Accounts: custom user, profile, organisations and memberships.

Roles are per-organisation and per-project, not a single global flag:
a user can be a manager on one project and a developer on another.
See `permissions.py` for the helpers that enforce this.
"""
from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.text import slugify


class User(AbstractUser):
    """DevSync user. Email is unique and used for invitations."""

    email = models.EmailField(unique=True)

    class Meta:
        ordering = ["username"]

    def __str__(self):  # pragma: no cover - admin display
        return self.username


class UserProfile(models.Model):
    """Extra data about a user, kept off the auth table on purpose."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    # Skills are a plain list of strings, e.g. ["python", "react"].
    # The workload engine (Phase 4) matches these against task tags.
    skills = models.JSONField(default=list, blank=True)
    capacity_hours_per_week = models.PositiveIntegerField(
        default=40,
        help_text="How many hours per week this developer is available.",
    )
    bio = models.TextField(blank=True)

    def __str__(self):  # pragma: no cover - admin display
        return f"Profile of {self.user.username}"


class Organization(models.Model):
    """A company / university team that owns projects."""

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="organizations_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or "organization"
            slug = base
            n = 2
            while Organization.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{n}"
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):  # pragma: no cover - admin display
        return self.name


class OrganizationMembership(models.Model):
    """One user's role inside one organisation."""

    ROLE_ADMIN = "admin"
    ROLE_MANAGER = "manager"
    ROLE_DEVELOPER = "developer"
    ROLE_CHOICES = [
        (ROLE_ADMIN, "Admin"),
        (ROLE_MANAGER, "Project Manager"),
        (ROLE_DEVELOPER, "Developer"),
    ]

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="memberships"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="organization_memberships",
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_DEVELOPER)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("organization", "user")
        ordering = ["organization", "user__username"]

    def __str__(self):  # pragma: no cover - admin display
        return f"{self.user.username} — {self.role} @ {self.organization.name}"
