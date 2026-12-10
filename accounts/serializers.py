"""Serializers for registration, token login and the profile endpoints."""
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """Everything the frontend is allowed to see about a signed-in user."""

    class Meta:
        model = User
        fields = ("id", "email", "display_name", "phone", "role", "is_staff")
        read_only_fields = fields


class UserUpdateSerializer(serializers.ModelSerializer):
    """Profile edits. Role and email are not editable through the API."""

    class Meta:
        model = User
        fields = ("display_name", "phone")
        extra_kwargs = {
            "display_name": {"allow_blank": True},
            "phone": {"allow_blank": True},
        }

    def validate_display_name(self, value: str) -> str:
        return value.strip()

    def validate_phone(self, value: str) -> str:
        return value.strip()


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        style={"input_type": "password"},
    )
    display_name = serializers.CharField(
        max_length=80, required=False, allow_blank=True
    )
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True)

    def validate_email(self, value: str) -> str:
        email = User.objects.normalize_email(value).lower()
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError(
                "An account with this email address already exists."
            )
        return email

    def validate_password(self, value: str) -> str:
        validate_password(value)
        return value

    def validate_display_name(self, value: str) -> str:
        return value.strip()

    def validate_phone(self, value: str) -> str:
        return value.strip()

    def create(self, validated_data):
        # Registration always creates a customer; the owner account is made
        # with `createsuperuser` or the Django admin.
        return User.objects.create_user(**validated_data)


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Adds the user to the login response, and normalises the email."""

    def validate(self, attrs):
        field = self.username_field
        if isinstance(attrs.get(field), str):
            attrs[field] = attrs[field].strip().lower()
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data
