from django.urls import path
from . import views

urlpatterns = [
    # Document management
    path('', views.DocumentListView.as_view(), name='document_list'),
    path('documents/', views.DocumentListView.as_view(), name='documents'),
    path('documents/upload/', views.DocumentUploadView.as_view(), name='document_upload'),
    path('documents/extract-all-pending/', views.ExtractAllPendingView.as_view(), name='extract_all_pending'),
    path('documents/bulk-mapping/', views.BulkMappingView.as_view(), name='bulk_mapping'),
    path('documents/<uuid:pk>/', views.DocumentDetailView.as_view(), name='document_detail'),
    path('documents/<uuid:pk>/delete/', views.DocumentDeleteView.as_view(), name='document_delete'),
    path('documents/<uuid:pk>/map/', views.TriggerMappingView.as_view(), name='document_map'),
    
    # Question management
    path('questions/', views.QuestionListView.as_view(), name='question_list'),
    path('questions/create/', views.QuestionCreateView.as_view(), name='question_create'),
    path('questions/<int:pk>/', views.QuestionDetailView.as_view(), name='question_detail'),
    path('questions/<int:pk>/edit/', views.QuestionUpdateView.as_view(), name='question_update'),
    path('questions/<int:pk>/delete/', views.QuestionDeleteView.as_view(), name='question_delete'),
    
    # Mapping review (Phase 6)
    path('mappings/', views.MappingListView.as_view(), name='mapping_list'),
    path('mappings/<int:pk>/', views.MappingDetailView.as_view(), name='mapping_detail'),
    path('mappings/<int:pk>/verify/', views.MappingVerifyView.as_view(), name='mapping_verify'),
    path('mappings/<int:pk>/reject/', views.MappingRejectView.as_view(), name='mapping_reject'),
    path('mappings/<int:pk>/notes/', views.MappingUpdateNotesView.as_view(), name='mapping_update_notes'),
    path('mappings/bulk/', views.MappingBulkActionView.as_view(), name='mapping_bulk_action'),
]
