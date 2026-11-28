from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password

from .models import Direccion, Perfil


class RegistroForm(forms.Form):
    nombre_completo = forms.CharField(
        label="Nombre completo",
        max_length=150,
        widget=forms.TextInput(attrs={"autocomplete": "name", "placeholder": "Tu nombre"}),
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
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label="Repite la contraseña",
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

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get("password1")
        confirmation = cleaned.get("password2")
        email = cleaned.get("email")

        if password and confirmation and password != confirmation:
            self.add_error("password2", "Las contraseñas no coinciden.")
        if password:
            user_model = get_user_model()
            candidate = user_model(username=email or "", email=email or "")
            try:
                validate_password(password, user=candidate)
            except forms.ValidationError as error:
                self.add_error("password1", error)
        return cleaned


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
