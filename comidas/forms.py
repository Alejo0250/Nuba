from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.db.models import Q

from .models import Direccion, Perfil


class RegistroForm(forms.Form):
    nombre_completo = forms.CharField(
        label="Nombre completo",
        max_length=150,
        widget=forms.TextInput(attrs={"autocomplete": "name", "placeholder": "Tu nombre"}),
    )
    username = forms.CharField(
        label="Nombre de usuario",
        max_length=150,
        widget=forms.TextInput(attrs={
            "autocomplete": "username",
            "autocapitalize": "none",
            "spellcheck": "false",
            "placeholder": "Ej. alejo123",
        }),
    )
    email = forms.EmailField(
        label="Correo electrónico",
        widget=forms.EmailInput(attrs={"autocomplete": "email", "placeholder": "tucorreo@ejemplo.com"}),
    )
    celular = forms.CharField(
        label="Celular",
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={"autocomplete": "tel", "placeholder": "Tu número de celular"}),
    )
    direccion = forms.CharField(
        label="Dirección de entrega",
        max_length=255,
        widget=forms.TextInput(attrs={"autocomplete": "street-address", "placeholder": "Calle, número y distrito"}),
    )
    password1 = forms.CharField(
        label="Contraseña",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label="Repite la contraseña",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        user_model = get_user_model()
        if user_model.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Ya existe una cuenta con este correo.")
        if user_model.objects.filter(username__iexact=email).exists():
            raise forms.ValidationError("Este correo ya está registrado.")
        return email

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if "@" in username:
            raise forms.ValidationError("El nombre de usuario no debe incluir @.")

        user_model = get_user_model()
        username_field = user_model._meta.get_field("username")
        username = username_field.clean(username, None)
        if user_model.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Ese nombre de usuario ya está en uso.")
        if user_model.objects.filter(email__iexact=username).exists():
            raise forms.ValidationError("Ese nombre de usuario coincide con un correo registrado.")
        return username

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get("password1")
        confirmation = cleaned.get("password2")

        if password and confirmation and password != confirmation:
            self.add_error("password2", "Las contraseñas no coinciden.")
        return cleaned


class InicioSesionForm(AuthenticationForm):
    """Permite autenticarse con el nombre de usuario o el correo electrónico."""

    def clean(self):
        identifier = (self.cleaned_data.get("username") or "").strip()
        if identifier:
            user_model = get_user_model()
            usuario = user_model.objects.filter(
                Q(username__iexact=identifier) | Q(email__iexact=identifier)
            ).first()
            if usuario:
                self.cleaned_data["username"] = usuario.get_username()
        return super().clean()


class PerfilForm(forms.ModelForm):
    PREFERENCIAS = (
        ("vegetariano", "Vegetariano"),
        ("sin_lactosa", "Sin lactosa"),
        ("casero_tradicional", "Casero tradicional"),
        ("alto_en_proteinas", "Alto en proteínas"),
        ("ninguna_especial", "Ninguna en especial"),
    )
    preferencias = forms.MultipleChoiceField(
        label="Preferencias alimentarias",
        choices=PREFERENCIAS,
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = Perfil
        fields = ("nombre_completo", "celular")
        labels = {"nombre_completo": "Nombre completo", "celular": "Celular"}
        widgets = {
            "nombre_completo": forms.TextInput(attrs={"autocomplete": "name"}),
            "celular": forms.TextInput(attrs={"autocomplete": "tel"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["preferencias"].initial = self.instance.preferencias_alimentarias

    def save(self, commit=True):
        perfil = super().save(commit=False)
        perfil.preferencias_alimentarias = self.cleaned_data["preferencias"]
        if commit:
            perfil.save()
        return perfil


class DireccionForm(forms.ModelForm):
    class Meta:
        model = Direccion
        fields = ("tipo", "direccion", "referencia", "es_predeterminada")
        labels = {
            "tipo": "Guardar como",
            "direccion": "Dirección",
            "referencia": "Referencia (opcional)",
            "es_predeterminada": "Usar como dirección principal",
        }
        widgets = {
            "direccion": forms.TextInput(attrs={"autocomplete": "street-address"}),
            "referencia": forms.TextInput(attrs={"placeholder": "Piso, color de puerta u otra referencia"}),
        }


class CheckoutForm(forms.Form):
    direccion_guardada = forms.ModelChoiceField(
        label="Dirección guardada",
        queryset=Direccion.objects.none(),
        required=False,
        widget=forms.RadioSelect,
    )
    usar_nueva_direccion = forms.BooleanField(
        label="Enviar a otra dirección",
        required=False,
    )
    tipo_direccion_nueva = forms.ChoiceField(
        label="Guardar como",
        choices=Direccion.Tipo.choices,
        required=False,
    )
    direccion_nueva = forms.CharField(
        label="Nueva dirección",
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={"autocomplete": "street-address", "placeholder": "Calle, número y distrito"}),
    )
    referencia_nueva = forms.CharField(
        label="Referencia (opcional)",
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Piso, color de puerta u otra referencia"}),
    )
    metodo_pago = forms.ChoiceField(
        label="Método de pago",
        choices=(
            ("yape", "Yape"),
            ("plin", "Plin"),
            ("efectivo", "Efectivo al recibir"),
        ),
        widget=forms.RadioSelect,
    )

    def __init__(self, *args, usuario, **kwargs):
        super().__init__(*args, **kwargs)
        direcciones = Direccion.objects.filter(usuario=usuario)
        self.fields["direccion_guardada"].queryset = direcciones
        principal = direcciones.filter(es_predeterminada=True).first() or direcciones.first()
        if principal:
            self.fields["direccion_guardada"].initial = principal.pk
        else:
            self.fields["usar_nueva_direccion"].initial = True

    def clean(self):
        cleaned = super().clean()
        usar_nueva = cleaned.get("usar_nueva_direccion")
        direccion_guardada = cleaned.get("direccion_guardada")
        direccion_nueva = (cleaned.get("direccion_nueva") or "").strip()

        if usar_nueva and not direccion_nueva:
            self.add_error("direccion_nueva", "Escribe la dirección donde entregaremos el pedido.")
        elif not usar_nueva and not direccion_guardada:
            self.add_error("direccion_guardada", "Elige una dirección o escribe una nueva.")

        return cleaned
