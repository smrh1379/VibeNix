{ lib
, buildGoModule
, fetchFromGitHub
}:

buildGoModule rec {
  pname = "prometheus-storagebox-exporter";
  version = "0-unstable-2025-07-28";

  src = fetchFromGitHub {
      owner = "fleaz";
      repo = "prometheus-storagebox-exporter";
      hash = "sha256-HGUAvoLIVXwZT/CJ1yj9H6ClNRwiJ8rjjluAQ6GdBME=";
      rev = "e03cfd5f60f7847b74de2f6f47690bc03b7c157a";
    };

  vendorHash = "sha256-w2S8LWQyDLnUba7+YnTk7GhRXR/agbF5GFIeOPk8w64=";  # Use null if no vendor dependencies

  # Build specific package if not building all:
  # subPackages = [ "cmd/your-app" ];
}
