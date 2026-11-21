<?php
    $usuario = "root";
    $senha = "";
    $host = "localhost";
    $bd = "bdms";
    $porta = "3306";

    $conexao = mysqli_connect($host,$usuario,$senha,$bd,$porta);
    mysqli_set_charset($conexao,"utf8"); 
?>