{
  lib,
  python3Packages,
  fetchFromGitHub,
  fetchPypi,
}:

python3Packages.buildPythonApplication rec {
  pname = "developer-disk-image";
  version = "0.2.0";

  src = fetchPypi {
    pname = "developer_disk_image";
    inherit version;
    sha256 = "sha256-21aLIuwznYtWsprptCAjDq4yL+ab50zZn9Dv+w7y4o8=";
  };

  pyproject = true;

  # For pyproject.toml packaging: build metadata is read from pyproject.toml
  # and setuptools-scm provides the version information.

  nativeBuildInputs = with python3Packages; [
    setuptools
    wheel
    setuptools_scm
  ];

  propagatedBuildInputs = with python3Packages; [
    requests
  ];

  dependencies = with python3Packages; [
    # List runtime dependencies here
  ];

  # Optional: test dependencies
  # nativeCheckInputs = with python3Packages; [
  #   pytestCheckHook
  # ];

  # Optional: disable tests if they don't work in sandbox
  # doCheck = false;

  # Optional: specific tests to run
  # pytestFlagsArray = [
  #   "tests/"
  #   "-k 'not test_network'"
  # ];
}
