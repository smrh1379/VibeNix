{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonPackage rec {
  pname = "sigstore-models";
  version = "0.0.5";

  src = fetchFromGitHub {
    owner = "astral-sh";
    repo = "sigstore-models";
    rev = "v${version}";
    sha256 = "sha256-zlIZzfgHZPEuiZu3JNX74Cg1jPNaO1HUhMtpxoyOoqk=";
  };

  pyproject = true;

  propagatedBuildInputs = [
    python3Packages.pydantic
    python3Packages."typing-extensions"
  ];

  pythonImportsCheck = [
    "pydantic"
    "typing_extensions"
  ];

  nativeBuildInputs = [
    python3Packages."uv-build"
  ];
}
