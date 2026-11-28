{ lib
, buildGoModule
, fetchFromGitHub
}:

buildGoModule rec {
  pname = "gow";
  version = "0-unstable-2025-08-13";

  src = fetchFromGitHub {
      owner = "mitranim";
      repo = "gow";
      rev = "466e175ff6996eba082cb86ac7b43fc5f8f9c766";
      hash = "sha256-vfJ6AFkCeyGKWF/a26ulyErCjCng+uHJlLyRfBmtLs0=";
    };

  vendorHash = "sha256-L7H3tZQXfeDtWLMvxSMf4/Oez8OV5Q+NhKLkJ991sNA=";  # Use null if no vendor dependencies

  # Build specific package if not building all:
  # subPackages = [ "cmd/your-app" ];
}