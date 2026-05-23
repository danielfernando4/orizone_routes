from django.views.generic import TemplateView


class TripListView(TemplateView):
    template_name = "trips/trip_list.html"


class SearchView(TemplateView):
    template_name = "trips/search.html"
