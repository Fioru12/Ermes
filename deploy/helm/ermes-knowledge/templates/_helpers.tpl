{{/*
Expand the name of the chart.
*/}}
{{- define "ermes-knowledge.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "ermes-knowledge.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- if contains $name .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "ermes-knowledge.labels" -}}
helm.sh/chart: {{ include "ermes-knowledge.name" . }}-{{ .Chart.Version | replace "+" "_" }}
{{ include "ermes-knowledge.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "ermes-knowledge.selectorLabels" -}}
app.kubernetes.io/name: {{ include "ermes-knowledge.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/* Rifiuta le combinazioni in cui le istanze non vedrebbero gli stessi dati. */}}
{{- define "ermes-knowledge.checkReplicas" -}}
{{- $many := or .Values.autoscaling.enabled (gt (int .Values.replicaCount) 1) -}}
{{- if and $many (not .Values.config.databaseUrl) -}}
{{- fail "Piu' istanze richiedono PostgreSQL: imposta config.databaseUrl" -}}
{{- end -}}
{{- if and $many (or (not .Values.persistence.enabled) (ne .Values.persistence.accessMode "ReadWriteMany")) -}}
{{- fail "Piu' istanze richiedono un disco condiviso: persistence.enabled=true e persistence.accessMode=ReadWriteMany" -}}
{{- end -}}
{{- if and .Values.worker.enabled (not .Values.config.databaseUrl) -}}
{{- fail "Il worker separato richiede PostgreSQL: imposta config.databaseUrl" -}}
{{- end -}}
{{- end -}}

{{- define "ermes-knowledge.volumeMounts" -}}
{{- if .Values.persistence.enabled }}
volumeMounts:
  {{- range list "data" "storage" "security" "logs" "backups" "documenti" }}
  - name: ermes-data
    mountPath: /app/{{ . }}
    subPath: {{ . }}
  {{- end }}
{{- end }}
{{- end -}}

{{- define "ermes-knowledge.volumes" -}}
{{- if .Values.persistence.enabled }}
volumes:
  - name: ermes-data
    persistentVolumeClaim:
      claimName: {{ .Values.persistence.existingClaim | default (printf "%s-data" (include "ermes-knowledge.fullname" .)) }}
{{- end }}
{{- end -}}
