from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.generic import ListView, CreateView, UpdateView, DeleteView, DetailView, FormView, TemplateView, View

from .forms import TripForm, SearchForm
from .models import Trip, Reservation
from .paypal_client import get_paypal_client


class ConductorRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.role == 'conductor'


class PasajeroRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.role == 'pasajero'


class TripListView(LoginRequiredMixin, ConductorRequiredMixin, ListView):
    model = Trip
    template_name = 'trips/trip_list.html'
    context_object_name = 'trips'

    def get_queryset(self):
        return Trip.objects.filter(driver=self.request.user)


class TripCreateView(LoginRequiredMixin, ConductorRequiredMixin, CreateView):
    model = Trip
    form_class = TripForm
    template_name = 'trips/trip_form.html'
    success_url = reverse_lazy('trips:list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def get(self, request, *args, **kwargs):
        if not request.user.vehicles.exists():
            messages.warning(request, 'Debe registrar un vehículo antes de publicar un viaje.')
            return redirect('vehicles:create')
        return super().get(request, *args, **kwargs)

    def form_valid(self, form):
        form.instance.driver = self.request.user
        messages.success(self.request, 'Viaje publicado exitosamente.')
        return super().form_valid(form)


class TripUpdateView(LoginRequiredMixin, ConductorRequiredMixin, UpdateView):
    model = Trip
    form_class = TripForm
    template_name = 'trips/trip_form.html'
    success_url = reverse_lazy('trips:list')

    def get_queryset(self):
        return Trip.objects.filter(driver=self.request.user)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def get(self, request, *args, **kwargs):
        trip = self.get_object()
        if trip.reservations.filter(payment_status='paid').exists():
            messages.error(request, 'No se puede editar: el viaje ya tiene reservas confirmadas.')
            return redirect('trips:list')
        return super().get(request, *args, **kwargs)

    def form_valid(self, form):
        messages.success(self.request, 'Viaje actualizado exitosamente.')
        return super().form_valid(form)


class TripDeleteView(LoginRequiredMixin, ConductorRequiredMixin, DeleteView):
    model = Trip
    template_name = 'trips/trip_confirm_delete.html'
    success_url = reverse_lazy('trips:list')

    def get_queryset(self):
        return Trip.objects.filter(driver=self.request.user)

    def form_valid(self, form):
        trip = self.get_object()
        if trip.reservations.filter(payment_status='paid').exists():
            messages.error(self.request, 'No se puede eliminar: el viaje tiene reservas confirmadas.')
            return redirect('trips:list')
        messages.success(self.request, 'Viaje eliminado.')
        return super().form_valid(form)


class SearchView(LoginRequiredMixin, PasajeroRequiredMixin, FormView):
    template_name = 'trips/search.html'
    form_class = SearchForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        if self.request.method == 'GET' and self.request.GET:
            kwargs['data'] = self.request.GET
        return kwargs

    def form_valid(self, form):
        origin = form.cleaned_data.get('origin', '')
        destination = form.cleaned_data.get('destination', '')

        trips = Trip.objects.filter(status='active', departure_datetime__gt=timezone.now())

        if origin:
            trips = trips.filter(origin__icontains=origin)
        if destination:
            trips = trips.filter(destination__icontains=destination)

        trips = [t for t in trips if t.available_seats > 0]

        context = self.get_context_data(form=form, trips=trips)
        return self.render_to_response(context)


class TripDetailView(LoginRequiredMixin, DetailView):
    model = Trip
    template_name = 'trips/trip_detail.html'
    context_object_name = 'trip'

    def get_queryset(self):
        return Trip.objects.filter(status='active', departure_datetime__gt=timezone.now())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['user_has_chat'] = self.request.user.chat_rooms_as_passenger.filter(
            trip=self.object
        ).exists() if self.request.user.role == 'pasajero' else False
        return context


class CancelTripView(LoginRequiredMixin, ConductorRequiredMixin, DetailView):
    model = Trip
    template_name = 'trips/trip_cancel.html'
    context_object_name = 'trip'

    def get_queryset(self):
        return Trip.objects.filter(driver=self.request.user, status='active')

    def post(self, request, *args, **kwargs):
        trip = self.get_object()

        paypal = get_paypal_client()

        trip.status = 'cancelled'
        trip.save()

        refunded_count = 0
        for reservation in trip.reservations.filter(payment_status='paid'):
            try:
                paypal.refund_capture(reservation.paypal_capture_id)
                reservation.payment_status = 'refunded'
                reservation.save()
                refunded_count += 1
            except Exception:
                messages.error(request, f'Error al reembolsar reserva #{reservation.id}.')

        if refunded_count > 0:
            messages.success(request, f'Viaje cancelado. {refunded_count} reembolso(s) procesado(s).')
        else:
            messages.success(request, 'Viaje cancelado.')

        return redirect('trips:list')


class CreateReservationView(LoginRequiredMixin, View):
    def post(self, request, pk):
        trip = get_object_or_404(Trip, pk=pk, status='active')

        if request.user == trip.driver:
            messages.error(request, 'No puedes reservar tu propio viaje.')
            return redirect('trips:detail', pk=trip.pk)

        with transaction.atomic():
            trip = Trip.objects.select_for_update().get(pk=trip.pk)
            if trip.available_seats <= 0:
                messages.error(request, 'El viaje ya no tiene asientos disponibles.')
                return redirect('trips:detail', pk=trip.pk)

            reservation = Reservation.objects.create(
                passenger=request.user,
                trip=trip,
            )
            paypal = get_paypal_client()
            return_url = request.build_absolute_uri(
                reverse('trips:capture')
            )
            cancel_url = request.build_absolute_uri(
                reverse('trips:detail', kwargs={'pk': trip.pk})
            )

            try:
                order_id, approval_link = paypal.create_order(
                    value=trip.price_per_seat,
                    return_url=return_url,
                    cancel_url=cancel_url,
                )
                reservation.paypal_order_id = order_id
                reservation.save()
                return redirect(approval_link)
            except Exception:
                reservation.delete()
                messages.error(request, 'Error al procesar el pago. Intenta nuevamente.')
                return redirect('trips:detail', pk=trip.pk)


class CaptureOrderView(LoginRequiredMixin, View):
    def get(self, request):
        order_id = request.GET.get('token')
        if not order_id:
            messages.error(request, 'Token de orden no encontrado.')
            return redirect('home')

        reservation = get_object_or_404(Reservation, paypal_order_id=order_id, passenger=request.user)

        if reservation.payment_status == 'paid':
            return redirect('trips:reservation_success', pk=reservation.pk)

        paypal = get_paypal_client()

        try:
            capture_id, _ = paypal.capture_order(order_id)
            reservation.paypal_capture_id = capture_id
            reservation.payment_status = 'paid'
            reservation.save()
            return redirect('trips:reservation_success', pk=reservation.pk)
        except Exception:
            messages.error(request, 'Error al confirmar el pago. Contacta al soporte.')
            return redirect('trips:detail', pk=reservation.trip.pk)


class ReservationSuccessView(LoginRequiredMixin, DetailView):
    model = Reservation
    template_name = 'trips/reservation_success.html'
    context_object_name = 'reservation'

    def get_queryset(self):
        return Reservation.objects.filter(passenger=self.request.user)
