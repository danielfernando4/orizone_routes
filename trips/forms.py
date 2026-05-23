from django import forms
from django.utils import timezone

from .models import Trip


class TripForm(forms.ModelForm):
    class Meta:
        model = Trip
        fields = ['vehicle', 'origin', 'destination', 'departure_datetime', 'price_per_seat']
        labels = {
            'vehicle': 'Vehículo',
            'origin': 'Origen',
            'destination': 'Destino',
            'departure_datetime': 'Fecha y hora de salida',
            'price_per_seat': 'Precio por asiento ($)',
        }
        widgets = {
            'departure_datetime': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if self.user:
            self.fields['vehicle'].queryset = self.user.vehicles.all()

    def clean_departure_datetime(self):
        departure = self.cleaned_data['departure_datetime']
        if departure <= timezone.now():
            raise forms.ValidationError("La fecha de salida debe ser futura.")
        return departure

    def clean_price_per_seat(self):
        price = self.cleaned_data['price_per_seat']
        if price <= 0:
            raise forms.ValidationError("El precio debe ser mayor a 0.")
        return price


class SearchForm(forms.Form):
    origin = forms.CharField(label='Origen', max_length=255, required=False)
    destination = forms.CharField(label='Destino', max_length=255, required=False)

    def clean(self):
        cleaned_data = super().clean()
        origin = cleaned_data.get('origin')
        destination = cleaned_data.get('destination')
        if not origin and not destination:
            raise forms.ValidationError("Debe ingresar al menos un origen o un destino.")
        return cleaned_data
