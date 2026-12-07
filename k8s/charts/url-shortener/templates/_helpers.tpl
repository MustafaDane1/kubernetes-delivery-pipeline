{{/* Base name for all resources: the release name, e.g. "url-shortener". */}}
{{- define "url-shortener.fullname" -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "url-shortener.postgresqlName" -}}
{{- printf "%s-postgresql" (include "url-shortener.fullname" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{/* Labels on every resource (standard Kubernetes recommended labels).
Combined with one of the selector label sets below, which add name and instance. */}}
{{- define "url-shortener.labels" -}}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version }}
app.kubernetes.io/part-of: url-shortener
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}

{{/* Selector labels of the API pods. Must never change after the first install. */}}
{{- define "url-shortener.selectorLabels" -}}
app.kubernetes.io/name: url-shortener
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{- define "url-shortener.postgresqlSelectorLabels" -}}
app.kubernetes.io/name: postgresql
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{- define "url-shortener.databaseHost" -}}
{{- .Values.database.host | default (include "url-shortener.postgresqlName" .) -}}
{{- end -}}
