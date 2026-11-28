{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "sigstore-models";
  version = "0.0.5";

  src = fetchFromGitHub {
    owner = "astral-sh";
    repo = "sigstore-models";
    tag = "v${version}";
    hash = "sha256-zlIZzfgHZPEuiZu3JNX74Cg1jPNaO1HUhMtpxoyOoqk=";
  };

  pyproject = true;

  build-system = with python3Packages; [
    uv-build
  ];

  dependencies = with python3Packages; [
    pydantic
    typing-extensions
  ];

  pythonImportsCheck = [
    "sigstore_models"
  ];
}
