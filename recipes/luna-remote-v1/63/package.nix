{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "synology-srm";
  version = "0.2.3";

  src = fetchFromGitHub {
    owner = "aerialls";
    repo = "synology-srm";
    tag = "v${version}";
    hash = "sha256-qQxctw1UUs3jYve//irBni8rNKeld5u/bVtOwD2ofEQ=";
  };

  pyproject = true;

  build-system = with python3Packages; [
    poetry-core
  ];

  dependencies = with python3Packages; [
    (requests.overridePythonAttrs (oldAttrs: {
      version = "2.28.1";
      patches = [ ];
      src = fetchFromGitHub {
        owner = "psf";
        repo = "requests";
        tag = "v2.28.1";
        hash = "sha256-tHr0IJo6Ry3/6hptlDMqg+ScH3fHDyHOSxJKwFiT+/0=";
      };
      doCheck = false;
      dependencies = with python3Packages; [
        (charset-normalizer.overridePythonAttrs (oldAttrs: {
          version = "2.0.12";
          doCheck = false;
          src = fetchFromGitHub {
            owner = "Ousret";
            repo = "charset_normalizer";
            tag = "2.0.12";
            hash = "sha256-d5vWnZtFR669l1Meg4ZSsYIyBlJZya7SpXJMx2AP8NU=";
          };
        }))
        idna
        (urllib3.overridePythonAttrs (oldAttrs: {
          version = "1.26.20";
          doCheck = false;
        }))
        certifi
      ];
      pythonRelaxDeps = [
        "charset-normalizer"
        "urllib3"
      ];
    }))
  ];

  pythonImportsCheck = [
    "synology_srm"
  ];
}
