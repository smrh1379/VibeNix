{
  lib,
  python3Packages,
  fetchPypi,
}:

python3Packages.buildPythonApplication rec {
  pname = "kaiterra-async-client";
  version = "1.1.0";

  src = fetchPypi {
    inherit pname version;
    hash = "sha256-Wap+yJaIIwPfOUtbVijr85BU3F/JIN2p7nRWW3tsPP8=";
  };

  pyproject = true;

  build-system = with python3Packages; [
    setuptools
  ];

  dependencies = with python3Packages; [
    aiohttp
  ];

  pythonImportsCheck = [
    "kaiterra_async_client"
  ];
}
