from django.views.generic import TemplateView


class VehicleListView(TemplateView):
    template_name = "vehicles/vehicle_list.html"
