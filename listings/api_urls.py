from django.urls import path

from listings.api import (ListingDetailAPI, ListingListCreateAPI, ListingMineAPI, ListingModerateAPI,
                          ListingModerationListAPI, ListingPhotoUploadAPI, ListingStatusAPI,
                          LocationSearchAPI, SellerStorefrontAPI, listing_photo)

app_name = "listings_api"

urlpatterns = [
    path("", ListingListCreateAPI.as_view(), name="list"),
    path("mine/", ListingMineAPI.as_view(), name="mine"),
    path("locations/", LocationSearchAPI.as_view(), name="locations"),
    path("moderation/", ListingModerationListAPI.as_view(), name="moderation"),
    path("sellers/<int:user_id>/", SellerStorefrontAPI.as_view(), name="storefront"),
    path("photos/", ListingPhotoUploadAPI.as_view(), name="photo_upload"),
    path("photos/<uuid:pk>/", listing_photo, name="photo"),
    path("<int:pk>/", ListingDetailAPI.as_view(), name="detail"),
    path("<int:pk>/status/", ListingStatusAPI.as_view(), name="status"),
    path("<int:pk>/moderate/", ListingModerateAPI.as_view(), name="moderate"),
]
